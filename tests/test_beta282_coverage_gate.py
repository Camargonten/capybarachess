"""Beta 282 (500#420 fechado): gate de teste do CI.

O item 420 pedia pyproject/pytest/coverage gate com teste isolado.
Fecha de verdade nesta rodada:
- pyproject.toml com [tool.pytest.ini_options] (testpaths, padrao de
  arquivos, pythonpath) e [tool.coverage.report] fail_under medido;
- CI (deploy.yml) instala coverage/pytest pinados, roda TODAS as
  suites sob `coverage run --parallel-mode` (processo isolado por
  suite com DATABASE_PATH descartavel, como antes), combina e impoe
  o gate com `coverage report` (falha o job abaixo do limiar);
- testes novos em funcao rodam pelo pytest configurado (este arquivo
  e o primeiro; as suites historicas seguem como processos isolados,
  desenho documentado desde a Beta 138).

Este teste e de funcoes (pytest) e tambem roda como script:
    DATABASE_PATH=<descartavel> python3 tests/test_beta282_coverage_gate.py
"""
import os 
import sys 
import tomllib 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))


def _read (rel ):
    with open (os .path .join (ROOT ,rel ),encoding ='utf-8')as fh :
        return fh .read ()


def _pyproject ():
    with open (os .path .join (ROOT ,'pyproject.toml'),'rb')as fh :
        return tomllib .load (fh )


def test_pyproject_pytest_config ():
    cfg =_pyproject ()
    ini =cfg ['tool']['pytest']['ini_options']
    assert ini ['testpaths']==['tests']
    assert 'test_*.py'in ini ['python_files']
    assert '.'in ini ['pythonpath']


def test_pyproject_coverage_gate ():
    cfg =_pyproject ()
    run =cfg ['tool']['coverage']['run']
    assert run ['source']==['xadrez','blueprints','core']
    assert 'core/engine.py'in run ['omit']
    fail_under =cfg ['tool']['coverage']['report']['fail_under']
    assert isinstance (fail_under ,int )
    assert 1 <=fail_under <=99 


def test_ci_wires_coverage_gate_and_pytest ():
    ci =_read ('.github/workflows/deploy.yml')
    assert 'coverage==7.18.0'in ci 
    assert 'pytest==9.2.0'in ci 
    assert 'coverage run --parallel-mode'in ci 
    # Suites de avaliacao rodam plain (custo do tracer medido na Beta 282).
    assert '*_eval.py'in ci 
    assert 'coverage combine'in ci 
    assert 'coverage report'in ci 
    assert 'pytest tests/test_beta282_coverage_gate.py'in ci 
    assert 'timeout-minutes: 60'in ci 


def test_version_pins_beta282 ():
# Beta 283: pinos de versao corrente atualizados (gate segue igual).
    assert f"APP_VERSION = '{APP_VERSION}'"in _read ('core/config.py')
    sw =_read ('static/sw.js')
    assert f'capybara-beta-shell-{SW_V}'in sw 
    assert f'?v={ASSET_V}'in sw 
    assert '?v=beta282'not in sw 
    tpl =_read ('templates/index.html/index.html')
    assert f'?v={ASSET_V}'in tpl 
    assert '?v=beta282'not in tpl 


def main ():
    fns =[(name ,fn )for name ,fn in sorted (globals ().items ())
    if name .startswith ('test_')and callable (fn )]
    failures =0 
    for name ,fn in fns :
        try :
            fn ()
            print ('ok -',name )
        except AssertionError as exc :
            failures +=1 
            print ('FALHA -',name ,':',exc )
    if failures :
        print ('\nBeta 282 (coverage gate): %d FALHA(s)'%failures )
        return 1 
    print ('\nBeta 282 (coverage gate): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
