"""Ciclo 2: credito de lag anti-forja (pool nao renasce, entrega verificada).

Simula a contabilidade do chamador: pool = orcamento + folga unica;
so o credito nao verificado consome o pool.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


os.environ.setdefault('DATABASE_PATH', '/tmp/ciclo2-lag.db')
from blueprints.game import (apply_lag_compensation, lag_compensation_budget,
                             GAME_LAG_ALLOWANCE_SECONDS)


def simulate(moves, budget, server, client_ms, premove, anim_ms, verified):
    used = 0.0
    charged = []
    for _ in range(moves):
        remaining = budget + GAME_LAG_ALLOWANCE_SECONDS - used
        elapsed = apply_lag_compensation(
            server, client_ms, budget_remaining=remaining,
            is_premove=premove, anim_delay_ms=anim_ms,
            verified_delivery=verified)
        credit = server - elapsed
        used += max(0.0, credit - (verified or 0.0))
        charged.append(elapsed)
    return used, charged


B = lag_compensation_budget(60)  # 1+0 -> 1.0
check(B == 1.0, 'orcamento 1+0 = 1.0s')

# Forja premove com entrega verificada curta (poll 0.2 + anim 0.275)
used, charged = simulate(20, B, 1.2, 0, True, 350, 0.475)
check(used <= B + GAME_LAG_ALLOWANCE_SECONDS + 1e-9,
      f'forja premove: pool usado {used:.2f} <= teto {B + GAME_LAG_ALLOWANCE_SECONDS:.2f}')
check(charged[0] >= 0.375 - 1e-9 and charged[-1] >= 0.725 - 1e-9,
      f'forja premove cobra {charged[0]:.3f} -> {charged[-1]:.3f}/lance')

# Forja sem registro de entrega: folga uma vez so
used, charged = simulate(20, B, 1.2, 0, True, 0, None)
check(used <= B + GAME_LAG_ALLOWANCE_SECONDS + 1e-9 and charged[-1] >= 1.19,
      f'forja sem registro: total limitado, ultimo cobra {charged[-1]:.2f}')

# Honesto premove Beta 332: servidor 0.80, entrega 0.475 -> cobra 0
elapsed = apply_lag_compensation(0.80, 0, budget_remaining=1.9,
                                 is_premove=True, anim_delay_ms=275,
                                 verified_delivery=0.475)
check(elapsed == 0.0, 'premove honesto 0.80 cobra 0')
used, charged = simulate(9, B, 0.675, 0, True, 275, 0.475)
check(all(c == 0.0 for c in charged), '9 premoves honestos cobram 0')

# Honesto normal Beta 332: servidor 0.85, cliente 400, anim 275 -> 0.40
elapsed = apply_lag_compensation(0.85, 400, budget_remaining=1.9,
                                 is_premove=False, anim_delay_ms=275,
                                 verified_delivery=0.475)
check(abs(elapsed - 0.40) < 1e-9, 'normal honesto cobra exatamente client_elapsed')

# Forja animacao declarada 350 capa em 275
used, charged = simulate(20, B, 1.2, 0, False, 350, 0.475)
check(charged[0] >= 0.375 - 1e-9, f'forja animacao cobra {charged[0]:.3f} no 1o lance')

# Compatibilidade sem orcamento e plausibilidade
check(abs(apply_lag_compensation(1.0, 0) - 0.75) < 1e-9, 'compat (1.0,0)=0.75')
check(apply_lag_compensation(5.0, 0, budget_remaining=1.9, is_premove=True) == 5.0,
      'forja >2s bloqueada')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OK')
