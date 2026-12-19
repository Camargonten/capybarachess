"""Beta 56: corrida no pareamento da fila ranqueada (join x poll de status).

Bug profundo: o /matchmaking/ranked/join lia o adversário da fila e criava a
partida sem reivindicar atomicamente a vaga dele (UPDATE sem guarda de
status, depois do INSERT). O poll de status pareia pelo
rematch_waiting_player, que NÃO toma a trava global do join. No PostgreSQL
(READ COMMITTED, trava por recurso) o poll podia reivindicar o mesmo
adversário no meio do join: os dois criavam partidas para ele e o UPDATE
cego do join sobrescrevia a vaga já pareada. Reproduzido na sequência exata
de SQL (join lê B -> poll reivindica B+C e cria a partida -> UPDATE antigo
do join sobrescreve): o jogador B terminava em DUAS partidas ativas.
No SQLite a trava de escrita serializa e o bug não aparece por HTTP, por
isso o teste HTTP cobre o fluxo normal + concorrência e a guarda atômica é
conferida estruturalmente.

Correção: o join reivindica a vaga do adversário ANTES de criar a partida
(UPDATE ... AND status = 'waiting', rowcount conferido); se a reivindicação
falha, volta para a fila como 'waiting' em vez de duplicar a partida.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta56.db python3 tests/test_beta56_audit.py
"""
import os 
import sys 
import threading 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
from core .db import get_db # noqa: E402
from core .security import limiter # noqa: E402
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

BASE_DIR =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
app =_install_csrf_client (xadrez .app )
errors =[]
PASSWORD ='Senha@56test'


def check (condition ,label ):
    print (('ok   'if condition else 'FALHA'),label )
    if not condition :
        errors .append (label )


def read (*parts ):
    return open (os .path .join (BASE_DIR ,*parts ),encoding ='utf-8').read ()


def register (name ):
    limiter ._requests .clear ()
    client =app .test_client ()
    client .post ('/register',json ={'username':name ,'password':PASSWORD })
    with get_db ()as conn :
        conn .execute (
        "UPDATE users SET google_sub = ?, google_email = ? WHERE username = ?",
        (f'sub-{name }',f'{name }@example.com',name ))
    return client 


def join_ranked (client ,time_control ='180,2'):
    limiter ._requests .clear ()
    return client .post ('/matchmaking/ranked/join',json ={
    'time_control':time_control ,'min_offset':-100 ,'max_offset':200 }).get_json ()


def active_games_of (name ):
    with get_db ()as conn :
        return [r ['id']for r in conn .execute (
        "SELECT id FROM games WHERE status = 'active' AND game_type = 'pvp' "
        "AND (white_user = ? OR black_user = ?)",(name ,name )).fetchall ()]


ana =register ('queue_a')
bia =register ('queue_b')
cleo =register ('queue_c')

# --- 1) fluxo normal: B espera, A entra e pareia com B ----------------------
resp_b =join_ranked (bia )
check (resp_b .get ('status')=='queued','primeiro jogador entra na fila como waiting')

resp_a =join_ranked (ana )
check (resp_a .get ('status')=='matched'and resp_a .get ('game_id'),
'segundo jogador pareia e recebe a partida')
gid =resp_a .get ('game_id')or ''
check (active_games_of ('queue_b')==[gid ],'B está exatamente na partida criada')
check (active_games_of ('queue_a')==[gid ],'A está exatamente na mesma partida')
with get_db ()as conn :
    rows ={r ['username']:r for r in conn .execute (
    "SELECT username, status, game_id FROM ranked_queue WHERE username IN ('queue_a', 'queue_b')")}
check ('queue_b'in rows and rows ['queue_b']['status']=='matched'and rows ['queue_b']['game_id']==gid ,
'vaga de B marcada matched com o game_id certo')
check ('queue_a'in rows and rows ['queue_a']['status']=='matched'and rows ['queue_a']['game_id']==gid ,
'linha de A marcada matched com o mesmo game_id')

# --- 2) concorrência: join de A/C e poll de B ao mesmo tempo ----------------
# Limpa a fila/partida anterior do cenário e coloca B esperando de novo.
with get_db ()as conn :
    conn .execute ("DELETE FROM ranked_queue")
    conn .execute ("UPDATE games SET status = 'aborted' WHERE status = 'active' AND game_type = 'pvp'")
resp_b =join_ranked (bia )
check (resp_b .get ('status')=='queued','B volta a esperar para o teste de corrida')

results ={}


def do_join (name ,client ):
    try :
        results [name ]=join_ranked (client )
    except Exception as exc :# noqa: BLE001
        results [name ]={'error':repr (exc )}


def do_poll ():
    try :
        limiter ._requests .clear ()
        results ['poll_b']=bia .get ('/matchmaking/ranked/status').get_json ()
    except Exception as exc :# noqa: BLE001
        results ['poll_b']={'error':repr (exc )}


threads =[
threading .Thread (target =do_join ,args =('queue_a',ana )),
threading .Thread (target =do_join ,args =('queue_c',cleo )),
threading .Thread (target =do_poll ),
]
for t in threads :
    t .start ()
for t in threads :
    t .join (timeout =30 )

check ('error'not in str (results .get ('queue_a',{})),'join concorrente de A sem erro')
check ('error'not in str (results .get ('queue_c',{})),'join concorrente de C sem erro')
b_games =active_games_of ('queue_b')
check (len (b_games )==1 ,f'B termina em exatamente 1 partida ativa (veio {len (b_games )})')
a_games =active_games_of ('queue_a')
c_games =active_games_of ('queue_c')
check (len (a_games )<=1 and len (c_games )<=1 ,'A e C têm no máximo 1 partida ativa cada')
with get_db ()as conn :
    q =conn .execute (
    "SELECT game_id FROM ranked_queue WHERE username = 'queue_b'").fetchone ()
check (q is not None and q ['game_id']==(b_games [0 ]if b_games else None ),
'vaga de B aponta para a única partida dele')

# --- 3) guarda atômica no código do join ------------------------------------
src =read ('blueprints','game.py')
check ("UPDATE ranked_queue SET status = 'matched', game_id = ? WHERE CAST(username AS TEXT) = ? AND CAST(status AS TEXT) = 'waiting'"
in src ,'join reivindica a vaga do adversário com guarda de status')
check ("claimed.rowcount < 1"in src ,'join confere o rowcount da reivindicação')# Beta 121: gemeas >=1

# --- 4) versão ----------------------------------------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v63')

print ()
if errors :
    print (f'{len (errors )} FALHA(S):')
    for e in errors :
        print (' -',e )
    sys .exit (1 )
print ('Beta 56 OK')
