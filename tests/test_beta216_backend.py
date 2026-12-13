"""Beta 216 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: os literais do K FIDE e da
escala de expectativa de Elo em core/rating.py nomeados
numa fonte so, com os MESMOS valores de antes —
ELO_EXPECTED_DIFF_CAP = 400.0 (teto da diferenca nos dois
lados da formula), FIDE_K_ELITE_THRESHOLD = 2400,
FIDE_K_ELITE = 10 e FIDE_K_BASE = 20. blueprints/game.py
nao muda nesta rodada (o AST normalizado travado desde a
Beta 213 segue o mesmo; a suite dos testes de backend
antigos prova). Os LIMIT e * 86400 dentro do SQL, os
codigos HTTP de resposta e as conversoes de unidade
seguem literais de proposito, como antes.
O item 100 segue aberto: restam os demais literais de
core/* (db, engine, auth_sessions etc.).

Este teste trava valor/uso, confere as constantes no
modulo real e exercita fronteiras lado a lado com os
literais antigos (K em 2399/2400, expectativa com clamp,
compute_update FIDE nos dois lados do limiar).

DATABASE_PATH=<descartavel> python3 tests/test_beta216_backend.py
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
check('ELO_EXPECTED_DIFF_CAP = 400.0' in rating_src,
      'constante ELO_EXPECTED_DIFF_CAP = 400.0')
check('FIDE_K_ELITE_THRESHOLD = 2400' in rating_src,
      'constante FIDE_K_ELITE_THRESHOLD = 2400')
check('FIDE_K_ELITE = 10' in rating_src, 'constante FIDE_K_ELITE = 10')
check('FIDE_K_BASE = 20' in rating_src, 'constante FIDE_K_BASE = 20')
fonte_k = inspect.getsource(__import__('core.rating', fromlist=['fide_k']).fide_k)
check('rating >= 2400' not in fonte_k
      and 'rating >= FIDE_K_ELITE_THRESHOLD' in fonte_k,
      'fide_k pelo nome, sem literal antigo no uso')
fonte_exp = inspect.getsource(
    __import__('core.rating', fromlist=['expected_score']).expected_score)
check('400.0' not in fonte_exp
      and fonte_exp.count('ELO_EXPECTED_DIFF_CAP') >= 3,
      'expected_score pelo nome, sem literal antigo no uso')

from core.rating import (  # noqa: E402
    ELO_EXPECTED_DIFF_CAP, FIDE_K_BASE, FIDE_K_ELITE,
    FIDE_K_ELITE_THRESHOLD, compute_update, expected_score, fide_k)

check(ELO_EXPECTED_DIFF_CAP == 400.0, 'valor ELO_EXPECTED_DIFF_CAP')
check(FIDE_K_ELITE_THRESHOLD == 2400, 'valor FIDE_K_ELITE_THRESHOLD')
check(FIDE_K_ELITE == 10 and FIDE_K_BASE == 20, 'valores FIDE_K_*')

# --- fronteiras lado a lado com os literais antigos -------------------
check(fide_k(2399) == 20, 'K abaixo do limiar segue 20')
check(fide_k(2400) == 10, 'K no limiar segue 10')
check(fide_k(3000) == 10 and fide_k(400) == 20,
      'K nas pontas segue como antes')
check(expected_score(400, 400) == 0.5, 'expectativa igual segue 0,5')
check(expected_score(0, 400) == 1.0 / (1.0 + 10.0 ** (400.0 / 400.0)),
      'expectativa com 400 de diferenca segue a formula antiga')
check(expected_score(0, 100000) == expected_score(0, 400),
      'clamp de 400 segue: diferenca gigante vale a mesma de 400')
check(expected_score(100000, 0) == expected_score(400, 0),
      'clamp simetrico segue como antes')

# compute_update FIDE (pos-calib2): K=10 rende metade de K=20
# contra adversario de mesma forca vencendo.
upd_elite = compute_update(2400, 2400, 10, 2400, 1.0)
check(upd_elite['phase'] == 'fide' and upd_elite['delta'] == 5
      and upd_elite['new_rating'] == 2405,
      'vitoria FIDE em 2400 rende +5 (K=10), como antes')
upd_base = compute_update(2399, 2399, 10, 2399, 1.0)
check(upd_base['phase'] == 'fide' and upd_base['delta'] == 10
      and upd_base['new_rating'] == 2409,
      'vitoria FIDE em 2399 rende +10 (K=20), como antes')
upd_loss = compute_update(2400, 2400, 10, 2400, 0.0)
check(upd_loss['delta'] == -5 and upd_loss['new_rating'] == 2395,
      'derrota FIDE em 2400 rende -5 (K=10), como antes')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 216 (backend) verde.')
