"""Ciclo 2 QA: versao corrente lida da fonte (core/config.py).

Pins antigos comparavam com literal historico (beta.335) e quebravam
a cada beta nova sem provar nada. Agora provam consistencia: config,
SW e assets na MESMA beta. O gate literal da beta corrente fica em
tests/test_beta345_gate.py.
"""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


APP_VERSION = re.search(
    r"APP_VERSION = '([^']+)'", _read('core', 'config.py')).group(1)
BETA = int(re.search(r'beta\.(\d+)', APP_VERSION).group(1))
ASSET_V = f'beta{BETA}'   # ?v=beta345
SW_V = f'v{BETA}'         # capybara-beta-shell-v345
