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
import re 
import sys 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))

# Ciclo 9: conjunto EXATO da bateria PG (deploy.yml tem de listar
# as mesmas, nem mais nem menos) — test_ciclo8_back e
# test_ciclo9_back entraram p/ Bermuda CAST/esqueleto nao
# regredirem no Neon. Ciclo 10: test_ciclo10_back (NUL, data
# impossivel, cura de missoes, ordem NULL, clamp int4) idem.
# Ciclo 11: test_ciclo11_back idem — 8.
# Ciclo 12: test_ciclo12_back idem — 9.
BATERIA =[
'tests/test_persistence.py',
'tests/test_beta54_audit.py',
'tests/test_beta58_audit.py',
'tests/smoke_api.py',
'tests/test_ciclo8_back.py',
'tests/test_ciclo9_back.py',
'tests/test_ciclo10_back.py',
# Ciclo 11: test_ciclo11_back (esqueleto de clube, admin
# hibrido, fila x bloqueio, reservados, Cf/fold/404) idem.
'tests/test_ciclo11_back.py',
# Ciclo 12: test_ciclo12_back (bloqueio desafio/convite/presente,
# perfil/clube UNION+secoes, overview missoes hibrido) idem.
'tests/test_ciclo12_back.py',
# Ciclo 13: test_ciclo13_back (bloqueio entrada/chat clube,
# overview inventario sem JOIN, defer/section, modal) idem.
'tests/test_ciclo13_back.py',
# Ciclo 14: test_ciclo14_back (offset/invisivel/bio/bloqueio
# pendentes, overview agg por bucket) idem — 11.
'tests/test_ciclo14_back.py',
# Ciclo 15: test_ciclo15_back (diploma com teto na meta,
# indices de clube, busca truncada, home ETag, DM assinatura)
# idem — 12.
'tests/test_ciclo15_back.py',
# Ciclo 16: test_ciclo16_back (state 1 reconstrucao, indices
# desafios/convites, immutable so 200/ciclo atual, invisivel
# mongol, plural reservado, bloqueio guerra, diploma CTE)
# idem — 13.
'tests/test_ciclo16_back.py',
]


def _ci ():
    with open (os .path .join (ROOT ,'.github/workflows/deploy.yml'),
    encoding ='utf-8')as fh :
        return fh .read ()


def test_pg_battery_named_and_wired ():
    ci =_ci ()
    assert 'PostgreSQL test battery (500#421)'in ci 
    assert 'PostgreSQL persistence suite'not in ci 


def test_pg_battery_suites_and_reset ():
    ci =_ci ()
    for suite in BATERIA :
        assert suite in ci ,suite 
        # schema vazio antes de cada suite (banco novo por processo)
    assert 'DROP SCHEMA public CASCADE'in ci 
    assert 'CREATE SCHEMA public'in ci 
    assert 'psycopg2.connect'in ci 
    # execucao contra o PG real, sob coverage como o resto do job
    assert 'DATABASE_URL: postgresql://'in ci 
    assert 'coverage run --parallel-mode "$suite"'in ci 


def test_coverage_gate_still_wired ():
# a Beta 282 (500#420) nao pode regredir com a mudanca da 421
    ci =_ci ()
    assert 'coverage combine'in ci 
    assert 'coverage report'in ci 
    assert 'pytest==9.2.0'in ci 


def test_version_is_beta283 ():
    with open (os .path .join (ROOT ,'core/config.py'),
    encoding ='utf-8')as fh :
        assert f"APP_VERSION = '{APP_VERSION}'"in fh .read ()



def test_pg_battery_exact_set ():
    # Ciclo 9: a lista do passo PG no deploy.yml e exatamente a
    # BATERIA (ordem incluida) — suite a mais/a menos reprova.
    ci =_ci ()
    m =re .search (r'for suite in ([^;]+); do',ci [ci .find ('PostgreSQL test battery'):])
    assert m , 'lista da bateria PG nao encontrada'
    assert m .group (1 ).split ()==BATERIA ,m .group (1 )


def test_pg_ci_passwords_match ():
    # Ciclo 9 P1: senha do servico postgres == senha da
    # DATABASE_URL do passo PG (divergentes, a bateria falhava na
    # autenticacao antes da 1a suite).
    ci =_ci ()
    svc =re .search (r'POSTGRES_PASSWORD:\s*(\S+)',ci )
    url =re .search (r'DATABASE_URL: postgresql://[^:/@]+:([^@]+)@',ci )
    assert svc and url , 'senhas do CI nao encontradas'
    assert svc .group (1 )==url .group (1 )


if __name__ =='__main__':
    failures =[]
    for _name ,_fn in sorted (globals ().items ()):
        if _name .startswith ('test_')and callable (_fn ):
            try :
                _fn ()
                print ('ok  ',_name )
            except AssertionError as exc :
                failures .append ((_name ,exc ))
                print ('FALHA',_name ,exc )
    sys .exit (1 if failures else 0 )
