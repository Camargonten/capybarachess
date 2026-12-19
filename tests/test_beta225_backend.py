"""Beta 225 (backend): analise de partida cancelavel (500#380).

Antes, fechar a revisao segurava a vaga global da analise ate o
fim do orcamento (~42 s). Agora:

- analyze_game aceita is_cancelled e sai com AnalysisCancelled
  antes da 1a posicao, no meio da 1a passada e no refinamento;
  sem o callable, o comportamento nao muda;
- POST /game/<id>/analysis/cancel: so um dos jogadores cancela
  (403 p/ terceiro, 401 anonimo, 404 partida inexistente) e e
  idempotente sem calculo rodando (cancelled=False);
- cancelada em andamento: resposta 499 analysis_cancelled, nada
  gravado em cache, registro limpo e slot/trava liberados;
- frontend aborta o fetch (AbortController) e avisa o servidor
  (keepalive) ao sair da revisao, abrir outra partida, disparar
  nova analise ou fechar a pagina (pagehide).

DATABASE_PATH=<descartavel> python3 tests/test_beta226_backend.py
"""
import contextlib 
import os 
import sqlite3 
import sys 
import threading 
import time 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
sys .path .insert (0 ,ROOT )
sys .path .insert (0 ,os .path .join (ROOT ,'tests'))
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
check (f'?v={ASSET_V}'in tpl and '?v=beta224'not in tpl ,
'template so com assets beta226')

# --- toast de conexao em modo foco preservado --------------------------
toast_rule =('body.beta-focus #connection-toast '
'{ bottom: calc(150px + env(safe-area-inset-bottom, 0px)); }')
check (tpl .count (toast_rule )==1 ,
'regra CSS do toast em modo foco preservada 1x byte a byte')

# --- pecas do cancelamento declaradas ----------------------------------
analysis_src =read ('core','analysis.py')
check ('class AnalysisCancelled(Exception)'in analysis_src ,
'AnalysisCancelled declarada no core')
check ('is_cancelled=None'in analysis_src and analysis_src .count ('_cancelled()')>=3 ,
'analyze_game confere cancelamento (inicio + 2 passadas)')
game_src =read ('blueprints','game.py')
check ("'/game/<game_id>/analysis/cancel'"in game_src ,
'rota /analysis/cancel declarada')
check ('_analysis_cancels'in game_src and 'analysis_cancelled'in game_src ,
'registro de cancelamentos + error_code estavel')
check ('cancelReplayAnalysis'in tpl and 'AbortController'in tpl 
and 'pagehide'in tpl and 'signal: controller.signal'in tpl ,
'frontend aborta e avisa o servidor ao sair')

# --- unidade: cancelado antes de comecar (sem motor) -------------------
import core .analysis as analysis_mod # noqa: E402
from core .analysis import AnalysisCancelled ,analyze_game # noqa: E402

try :
    analyze_game (['e2e4','e7e5'],is_cancelled =lambda :True )
    check (False ,'cancelado antes de comecar levanta AnalysisCancelled')
except AnalysisCancelled :
    check (True ,'cancelado antes de comecar levanta AnalysisCancelled')


    # --- unidade: cancelado no meio da 1a passada (motor falso) ------------
class FakeEngine :
    """Motor que sempre falha: o loop cai p/ heuristica por posicao,
    entao o cancelamento do meio aparece sem precisar de binario."""

    def configure (self ,*args ,**kwargs ):
        pass 

    def analyse (self ,*args ,**kwargs ):
        raise RuntimeError ('motor falso')


@contextlib .contextmanager 
def fake_factory (timeout =None ):
    yield FakeEngine ()


calls ={'n':0 }


def is_cancelled_after_few ():
    calls ['n']+=1 
    return calls ['n']>3 


try :
    analyze_game (['e2e4','e7e5','g1f3','b8c6'],total_budget =5.0 ,
    engine_factory =fake_factory ,
    is_cancelled =is_cancelled_after_few )
    check (False ,'cancelado no meio levanta AnalysisCancelled')
except AnalysisCancelled :
    check (True ,'cancelado no meio levanta AnalysisCancelled')

    # --- HTTP: autenticacao do cancelamento --------------------------------
from _csrf_client import install # noqa: E402
from xadrez import create_app # noqa: E402

app =install (create_app ())
app .config ['TESTING']=True 


def register (name ):
    client =app .test_client ()
    resp =client .post ('/register',json ={
    'username':name ,'password':'senha-forte-225'})
    check (resp .status_code ==200 ,'registro %s'%name )
    return client 


alice =register ('alice225')
bob =register ('bob225')
anon =app .test_client ()

# Beta 225: bot valido pelo matchmake (fluxo do smoke) — numero
# solto pode nao existir no catalogo e o create recusa.
mm =alice .post ('/classic/matchmake',json ={
'mode':'blitz','min_offset':-100 ,'max_offset':200 })
bot =(mm .get_json ()or {}).get ('bot',{})
created =alice .post ('/game/create',json ={
'mode':'bot','color':'white','time_control':'180,2',
'bot_number':bot .get ('number',100 ),
'bot_rating':bot .get ('rating',800 ),
'classic_mode':'blitz','language':'pt'})
gid =created .get_json ().get ('game_id')
check (bool (gid ),'partida contra bot criada p/ o teste')
alice .post (f'/game/{gid }/move',json ={'move':'e2e4'})
finished =alice .post (f'/game/{gid }/resign',json ={})
check (finished .status_code ==200 ,'partida encerrada (resign)')

r =anon .post (f'/game/{gid }/analysis/cancel',json ={})
check (r .status_code ==401 ,'anonimo nao cancela (401)')
r =bob .post (f'/game/{gid }/analysis/cancel',json ={})
check (r .status_code ==403 ,'terceiro nao cancela (403)')
r =bob .post ('/game/inexistente225/analysis/cancel',json ={})
check (r .status_code ==404 ,'partida inexistente 404 no cancelamento')
r =alice .post (f'/game/{gid }/analysis/cancel',json ={})
body =r .get_json ()or {}
check (r .status_code ==200 and body .get ('success')is True 
and body .get ('cancelled')is False ,
'jogador sem calculo rodando: cancelled=False idempotente')

# --- HTTP: cancelamento em andamento libera slot e nao cacheia ---------
import blueprints .game as game_bp_mod # noqa: E402

real_analyze =analysis_mod .analyze_game 


def slow_analyze (moves_uci ,is_cancelled =None ,**kwargs ):
    deadline =time .time ()+10 
    while time .time ()<deadline :
        if is_cancelled is not None and is_cancelled ():
            raise AnalysisCancelled ('cancelada no teste')
        time .sleep (0.02 )
    return {'moves':[],'positions':[],'accuracy':{},
    'counts':{},'categories':{}}


analysis_mod .analyze_game =slow_analyze 
holder ={}


def run_analysis ():
    other =app .test_client ()
    other .post ('/login',json ={'username':'alice225',
    'password':'senha-forte-225'})
    resp =other .post (f'/game/{gid }/analysis',json ={})
    holder ['status']=resp .status_code 
    holder ['body']=resp .get_json (silent =True )or {}


try :
    worker =threading .Thread (target =run_analysis ,daemon =True )
    worker .start ()
    deadline =time .time ()+5 
    registered =False 
    while time .time ()<deadline :
        with game_bp_mod ._analysis_locks_guard :
            registered =str (gid )in game_bp_mod ._analysis_cancels 
        if registered :
            break 
        time .sleep (0.02 )
    check (registered ,'analise em andamento registrada p/ cancelamento')
    r =alice .post (f'/game/{gid }/analysis/cancel',json ={})
    body =r .get_json ()or {}
    check (r .status_code ==200 and body .get ('cancelled')is True ,
    'jogador cancela analise em andamento')
    worker .join (timeout =10 )
    check (not worker .is_alive (),'rota de analise saiu apos cancelamento')
    check (holder .get ('status')==499 
    and holder .get ('body',{}).get ('error_code')=='analysis_cancelled',
    'resposta 499 analysis_cancelled (%s)'%holder .get ('status'))
    db =sqlite3 .connect (os .environ ['DATABASE_PATH'])
    cached =db .execute (
    'SELECT COUNT(*) FROM game_analysis WHERE CAST(game_id AS TEXT) = ?',
    (str (gid ),)).fetchone ()[0 ]
    db .close ()
    check (cached ==0 ,'nada cacheado apos cancelamento')
    with game_bp_mod ._analysis_locks_guard :
        leftover =str (gid )in game_bp_mod ._analysis_cancels 
    check (not leftover ,'registro de cancelamento limpo ao sair')
    acquired =game_bp_mod ._analysis_semaphore .acquire (blocking =False )
    check (acquired ,'slot global da analise liberado')
    if acquired :
        game_bp_mod ._analysis_semaphore .release ()
finally :
    analysis_mod .analyze_game =real_analyze 

if errors :
    print ('\n%d verificacao(oes) falharam'%len (errors ))
    sys .exit (1 )
print ('\nbackend Beta 225 ok')
