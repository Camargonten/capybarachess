"""Beta 60: aceite de revanche sem trava do par e restauração duplicada.

Bugs reproduzidos antes da correção:

1. ``/game/rematch/respond`` era o único caminho que criava partida PvP sem
   conferir partida ativa dos dois jogadores (o aceite de desafio direto
   confere). Aceitar uma revanche já em outra partida ativa colocava o
   jogador em duas partidas ativas ao mesmo tempo.
2. A trava do aceite era por pedido (``rematch:{{id}}``). Com os dois pedidos
   cruzados pendentes (cada um pediu revanche), aceitar os dois criava duas
   partidas ativas para o mesmo par. Correção: trava pelo par ordenado de
   jogadores, conferência de partida ativa dentro da trava e UPDATE final
   só sobre ``status = 'pending'`` com ``rowcount`` (rollback da partida
   criada se outro caminho já respondeu).
3. ``/game/restore`` conferia "já tem partida ativa" e inseria a nova sem
   trava: dois POSTs simultâneos (duplo toque/retry em rede ruim) passavam
   na conferência e criavam duas partidas restauradas. Correção: lance do
   bot calculado FORA da transação e conferência+INSERT sob trava por
   usuário (``user-games:{{username}}``).
4. O precache do service worker ficou preso em ``?v=betaXXX`` desde a Beta
   54: as URLs pré-carregadas nunca eram as pedidas pelo HTML novo
   (``?v=betaXXX``...), então o shell offline nunca era pré-carregado de
   verdade. Correção: versões do precache iguais às do template, com teste
   de regressão comparando os dois.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta60.db python3 tests/test_beta60_audit.py
"""
import os 
import sys 
import threading 
import time 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
import blueprints .game as game_module # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
from core .db import get_db # noqa: E402
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
from core .security import limiter # noqa: E402

BASE_DIR =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
app =_install_csrf_client (xadrez .app )
errors =[]
PASSWORD ='senha-teste-60'


def read (*parts ):
    return open (os .path .join (BASE_DIR ,*parts ),encoding ='utf-8').read ()


def check (condition ,label ):
    print (('ok   'if condition else 'FALHA'),label )
    if not condition :
        errors .append (label )


def client ():
    limiter ._requests .clear ()
    return app .test_client ()


def register (c ,username ,link_google =True ):
    r =c .post ('/register',json ={'username':username ,'password':PASSWORD })
    assert r .status_code ==200 ,(username ,r .status_code ,r .get_json ())
    limiter ._requests .clear ()
    if link_google :
        with get_db ()as conn :
            conn .execute (
            "UPDATE users SET google_sub = ? WHERE username = ?",
            (f"sub-{username }",username ))
    return c 


def login (c ,username ):
    r =c .post ('/login',json ={'username':username ,'password':PASSWORD })
    assert r .status_code ==200 ,(username ,r .status_code ,r .get_json ())
    limiter ._requests .clear ()
    return c 


def insert_game (game_id ,white ,black ,status ):
    with get_db ()as conn :
        conn .execute ("""
            INSERT INTO games (
                id, white_user, black_user, creator_user, creator_color, game_type,
                time_initial, time_increment, white_time, black_time, last_move_time,
                fen, history, turn, status, rated, winner
            ) VALUES (?, ?, ?, ?, 'random', 'pvp', 180, 2, 180, 180, ?,
                      'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1',
                      '[]', 'w', ?, 0, ?)
        """,(game_id ,white ,black ,white ,time .time (),status ,
        'white'if status =='finished'else None ))


def active_games_for (username ):
    with get_db ()as conn :
        rows =conn .execute (
        "SELECT id FROM games WHERE status = 'active' "
        "AND (white_user = ? OR black_user = ?)",
        (username ,username )).fetchall ()
    return [r ['id']for r in rows ]


def rematch_request (c ,game_id ):
    r =c .post (f'/game/{game_id }/rematch',json ={})
    assert r .status_code ==200 ,(r .status_code ,r .get_json ())
    limiter ._requests .clear ()
    with get_db ()as conn :
        row =conn .execute (
        "SELECT id, status FROM rematch_requests WHERE game_id = ? "
        "ORDER BY id DESC LIMIT 1",(game_id ,)).fetchone ()
    return row ['id']


def rematch_respond (c ,request_id ,accept =True ):
    r =c .post ('/game/rematch/respond',
    json ={'request_id':request_id ,'accept':accept })
    limiter ._requests .clear ()
    return r 


    # --- A: aceitar revanche já em partida ativa criava a segunda -------------
ca =register (client (),'RematchA60')
cb =register (client (),'RematchB60')
insert_game ('beta60-finished-a','RematchA60','RematchB60','finished')
req_id =rematch_request (cb ,'beta60-finished-a')# B pede, A responde
insert_game ('beta60-active-a','RematchA60','Terceiro60','active')
before =len (active_games_for ('RematchA60'))
r =rematch_respond (ca ,req_id ,accept =True )
check (r .status_code ==409 ,
f'revanche aceita com partida ativa recusada (HTTP {r .status_code })')
check (len (active_games_for ('RematchA60'))==before ,
'nenhuma partida ativa nova criada no aceite recusado')
with get_db ()as conn :
    row =conn .execute (
    "SELECT status FROM rematch_requests WHERE id = ?",(req_id ,)).fetchone ()
check (row ['status']=='pending',
'pedido de revanche continua pendente para aceitar depois')

# --- B: pedidos cruzados aceitos os dois = duas partidas do mesmo par -----
cc =register (client (),'RematchC60')
cd =register (client (),'RematchD60')
insert_game ('beta60-finished-b','RematchC60','RematchD60','finished')
req_c =rematch_request (cc ,'beta60-finished-b')# C pede, D responde
req_d =rematch_request (cd ,'beta60-finished-b')# D pede, C responde
r1 =rematch_respond (cd ,req_c ,accept =True )
check (r1 .status_code ==200 and r1 .get_json ().get ('game_id'),
'primeiro aceite cruzado cria a revanche')
r2 =rematch_respond (cc ,req_d ,accept =True )
check (r2 .status_code ==409 ,
f'segundo aceite cruzado recusado com partida ativa (HTTP {r2 .status_code })')
check (len (active_games_for ('RematchC60'))==1 
and len (active_games_for ('RematchD60'))==1 ,
'exatamente uma partida ativa para o par')

# --- C: revanche normal continua funcionando -------------------------------
ce =register (client (),'RematchE60')
cf =register (client (),'RematchF60')
insert_game ('beta60-finished-c','RematchE60','RematchF60','finished')
req_e =rematch_request (ce ,'beta60-finished-c')
r =rematch_respond (cf ,req_e ,accept =True )
check (r .status_code ==200 and r .get_json ().get ('game_id'),
'aceite normal de revanche cria a partida')
r =rematch_respond (cf ,req_e ,accept =True )
check (r .status_code ==404 ,
f'resposta duplicada ao mesmo pedido recusada (HTTP {r .status_code })')

# --- D: dois restores simultâneos = duas partidas (bot lento no meio) -----
restore_user ='Restore60'
c1 =register (client (),restore_user ,link_google =False )
c2 =login (client (),restore_user )

original_bot_move =game_module .get_bot_move_fide 


def slow_bot_move (board ,rating ,remaining_time =None ,**kwargs ):
    time .sleep (0.5 )
    return ('e7e5',0 )


game_module .get_bot_move_fide =slow_bot_move 
results ={}


def do_restore (tag ,cli ):
    limiter ._requests .clear ()
    r =cli .post ('/game/restore',json ={
    'history':['e2e4'],'bot_number':1 ,'time_control':'180,2',
    'color':'white','white_time':180 ,'black_time':180 ,
    })
    results [tag ]=r .status_code 


try :
    t1 =threading .Thread (target =do_restore ,args =('t1',c1 ))
    t2 =threading .Thread (target =do_restore ,args =('t2',c2 ))
    t1 .start ()
    t2 .start ()
    t1 .join ()
    t2 .join ()
finally :
    game_module .get_bot_move_fide =original_bot_move 

check (sorted (results .values ())==[200 ,409 ],
f'restores simultâneos: um 200 e um 409 (veio {sorted (results .values ())})')
check (len (active_games_for (restore_user ))==1 ,
'exatamente uma partida restaurada ativa')

# --- E: precache do SW na mesma versão dos assets do template -------------
import re # noqa: E402

sw_versions =set (re .findall (r"\?v=(beta\d+)",read ('static','sw.js')))
html_versions =set (re .findall (r"\?v=(beta\d+)",read ('templates','index.html','index.html')))
check (sw_versions ==html_versions =={ASSET_V},
f'versões do precache do SW iguais às do template ({sorted (sw_versions )} x {sorted (html_versions )})')

# --- F: versão da Beta 60 nos três lugares ---------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v63')
check (f'?v={ASSET_V}'in read ('templates','index.html','index.html'),f'assets ?v={ASSET_V}')

if errors :
    print (f'\n{len (errors )} FALHA(s):')
    for label in errors :
        print (' -',label )
    sys .exit (1 )
print ('\nBeta 60: tudo certo.')
