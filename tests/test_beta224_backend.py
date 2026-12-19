"""Beta 224 (backend/infra) — 500#354 e #357 fechados, #91/#411 parcial.

- #354: metricas do pool do motor em core/engine.py (espera/busy/
  criados/descartados/devolvidos/falhas de encerramento) com
  snapshot engine_pool_metrics(); comportamento provado em
  tests/test_beta226_engine.py.
- #357: teste de vazamento com UCI falso que trava no meio da
  busca — processo morto, slot liberado, contador de volta ao
  base (mesmo arquivo de teste acima).
- #91/#411 (parcial): requirements.lock.txt pinado (diretas +
  transitivas) conferido no CI por scripts/check_lockfile.py;
  hashes sob o Python 3.14 do deploy seguem pendentes.
- Versao beta226 consistente em config, service worker e
  template; regra CSS do toast de conexao em modo foco
  preservada byte a byte (1x), como manda a rodada.

DATABASE_PATH=<descartavel> python3 tests/test_beta226_backend.py
"""
import os 
import subprocess 
import sys 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
sys .path .insert (0 ,ROOT )
errors =[]


def check (cond ,label ):
    print (('ok   'if cond else 'FALHA'),label )
    if cond :
        return 
    errors .append (label )


def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as f :
        return f .read ()


        # --- versao beta226 consistente ----------------------------------------
config =read ('core','config.py')
check (f"APP_VERSION = '{APP_VERSION}'"in config ,
'APP_VERSION beta226 no config')
sw =read ('static','sw.js')
check (f'capybara-beta-shell-{SW_V}'in sw and f'?v={ASSET_V}'in sw ,
'SW v226 + precache beta226')
tpl =read ('templates','index.html','index.html')
check (f'?v={ASSET_V}'in tpl and '?v=beta223'not in tpl ,
'template so com assets beta226')

# --- toast de conexao em modo foco preservado --------------------------
toast_rule =('body.beta-focus #connection-toast '
'{ bottom: calc(150px + env(safe-area-inset-bottom, 0px)); }')
check (tpl .count (toast_rule )==1 ,
'regra CSS do toast em modo foco preservada 1x byte a byte')

# --- #354: metricas declaradas no motor --------------------------------
engine_src =read ('core','engine.py')
for key in ('slots_acquired','busy_timeouts','engines_created',
'engines_discarded','engines_returned','shutdown_failures'):
    check ("'%s'"%key in engine_src ,'metrica %s declarada no pool'%key )
check ('def engine_pool_metrics()'in engine_src ,
'engine_pool_metrics() expoe o snapshot das metricas')

# --- #91/#411 parcial: lockfile confere com as diretas ------------------
lock_path =os .path .join (ROOT ,'requirements.lock.txt')
check (os .path .isfile (lock_path ),'requirements.lock.txt existe')
result =subprocess .run (
[sys .executable ,os .path .join (ROOT ,'scripts','check_lockfile.py')],
capture_output =True ,text =True ,cwd =ROOT ,timeout =60 )
check (result .returncode ==0 ,
'check_lockfile.py verde: %s'%(result .stdout .strip ()or result .stderr .strip ()))
ci =read ('.github','workflows','deploy.yml')
check ('scripts/check_lockfile.py'in ci ,
'CI roda a conferencia do lockfile')

if errors :
    print ('\n%d verificacao(oes) falharam'%len (errors ))
    sys .exit (1 )
print ('\nbackend Beta 224 ok')
