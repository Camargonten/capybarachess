#!/usr/bin/env python3
"""Retencao por inatividade: 24 meses (crianca: 12 meses).

Uso:
    python3 scripts/retention.py            # dry-run, so lista
    python3 scripts/retention.py --apply    # exclui de verdade
    python3 scripts/retention.py --apply --limit 20

A mesma regra roda oportunisticamente 1x/dia no servidor
(core/retention.py). DECISAO (docs/RETENCAO_DECISAO.md): nenhum
cron pago foi criado sem ordem do Gabriel; ativar o cron do host
rodando este script e pendencia pessoal dele e nao trava a
entrega. Ate la, a politica nao garante data exata.
"""
import argparse
import os
import sys

sys.path.insert(
    0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.db import init_db  # noqa: E402
from core.retention import run_retention  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true',
                        help='exclui as contas vencidas')
    parser.add_argument('--limit', type=int, default=100)
    args = parser.parse_args()
    init_db()
    result = run_retention(apply=args.apply,
                           limit=max(1, args.limit))
    verb = 'excluida' if args.apply else 'candidata'
    for item in result:
        print(f"{verb}: {item['username']} "
              f"(crianca={item['is_child']}, "
              f"ultima atividade={item['last_activity']}, "
              f"regra={item['months']} meses)")
    print(f"total: {len(result)}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
