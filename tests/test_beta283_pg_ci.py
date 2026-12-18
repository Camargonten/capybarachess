"""Beta 283 (500#421 fechado): bateria PostgreSQL ampliada no CI.

O item 421 reclamava que o CI so rodava test_persistence contra o
PostgreSQL real; o tradutor SQLite->PostgreSQL e o pool so eram
exercitados de verdade no SQLite (onde SQL quebrado pelo tradutor
passa despercebido). Fecha de verdade nesta rodada:

- deploy.yml: passo "PostgreSQL test battery (500#421)" roda
  test_persistence + test_beta54_audit + test_beta58_audit +
  smoke_api contra o servico PostgreSQL, cada suite comecando do
  schema vazio (DROP/CREATE SCHEMA public via psycopg2, dependencia
  ja existente), sob coverage --parallel-mode como as demais;
- as suites da bateria foram conferidas: o SQL direto dos testes
  beta54/beta58 e so entrada de translate_sql (funcao pura); a
  execucao real contra o PG exercita tradutor e pool pelo app.

Este teste e de funcoes (pytest) e tambem roda como script:
    DATABASE_PATH=<descartavel> python3 tests/test_beta283_pg_ci.py

Ressalva honesta: nao ha PostgreSQL nesta VM; a primeira execucao
real da bateria acontece no CI apos o push do Gabriel (mesma
ressalva da Beta 282 para o gate de cobertura).
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

BATERIA = [
    'tests/test_persistence.py',
    'tests/test_beta54_audit.py',
    'tests/test_beta58_audit.py',
    'tests/smoke_api.py',
]


def _ci():
    with open(os.path.join(ROOT, '.github/workflows/deploy.yml'),
              encoding='utf-8') as fh:
        return fh.read()


def test_pg_battery_named_and_wired():
    ci = _ci()
    assert 'PostgreSQL test battery (500#421)' in ci
    assert 'PostgreSQL persistence suite' not in ci


def test_pg_battery_suites_and_reset():
    ci = _ci()
    for suite in BATERIA:
        assert suite in ci, suite
    # schema vazio antes de cada suite (banco novo por processo)
    assert 'DROP SCHEMA public CASCADE' in ci
    assert 'CREATE SCHEMA public' in ci
    assert 'psycopg2.connect' in ci
    # execucao contra o PG real, sob coverage como o resto do job
    assert 'DATABASE_URL: postgresql://' in ci
    assert 'coverage run --parallel-mode "$suite"' in ci


def test_coverage_gate_still_wired():
    # a Beta 282 (500#420) nao pode regredir com a mudanca da 421
    ci = _ci()
    assert 'coverage combine' in ci
    assert 'coverage report' in ci
    assert 'pytest==9.2.0' in ci


def test_version_is_beta283():
    with open(os.path.join(ROOT, 'core/config.py'),
              encoding='utf-8') as fh:
        assert "APP_VERSION = '0.9.0-beta.335'" in fh.read()


if __name__ == '__main__':
    failures = []
    for _name, _fn in sorted(globals().items()):
        if _name.startswith('test_') and callable(_fn):
            try:
                _fn()
                print('ok  ', _name)
            except AssertionError as exc:
                failures.append((_name, exc))
                print('FALHA', _name, exc)
    sys.exit(1 if failures else 0)
