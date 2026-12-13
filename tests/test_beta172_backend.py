"""Beta 172 (backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado: numeros de regra da loja/promo em
blueprints/user.py (tetos de compra 15 e resgate 6 por janela de
60s, lockout de chute do promo 10 falhas/900s e tentativas da
escrita guardada 3+3). Viraram 7 constantes nomeadas comentadas
numa fonte so, com os MESMOS valores; nenhum SQL mudou. O item
100 segue aberto: restam estudos/missoes, custos do social e
demais blueprints.
DATABASE_PATH=/tmp/beta172_backend.db python3 tests/test_beta172_backend.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault('DATABASE_PATH', '/tmp/beta172_backend.db')
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


with open(os.path.join(ROOT, 'blueprints', 'user.py'),
          encoding='utf-8') as f:
    src = f.read()

ESPERADAS = {
    'PURCHASE_RATE_LIMIT': 15,
    'PURCHASE_WRITE_ATTEMPTS': 3,
    'PROMO_RATE_LIMIT': 6,
    'PROMO_LOCKOUT_MAX_FAILURES': 10,
    'PROMO_LOCKOUT_WINDOW_SECONDS': 900,
    'PROMO_UNLOCK_WRITE_ATTEMPTS': 3,
    'SHOP_PROMO_RATE_WINDOW_SECONDS': 60,
}
for nome, valor in ESPERADAS.items():
    check(f'{nome} = {valor} ' in src, f'constante {nome} = {valor}')
    check(src.count(nome) >= 2, f'{nome} usada alem da definicao')

for literal in ("max_requests=15, window_seconds=60)\ndef purchase",
                "max_requests=6, window_seconds=60",
                "peek_count(_promo_key, 900) >= 10",
                "retry_after(_promo_key, 10, 900) or 900"):
    check(literal not in src, f'literal antigo fora: {literal}')

import blueprints.user as user_mod  # noqa: E402

for nome, valor in ESPERADAS.items():
    check(getattr(user_mod, nome) == valor, f'valor runtime {nome}')

print('FALHAS:', errors if errors else 'nenhuma')
sys.exit(1 if errors else 0)
