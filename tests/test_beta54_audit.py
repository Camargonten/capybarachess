"""Beta 54: corrida entre /state (timeout/aborto) e lance jogado no limite.

Bugs profundos reproduzidos antes da correção:
1) O /state lê a partida sem transação imediata; se o jogador da vez joga
   no limite (dentro da graça de 0,5 s) enquanto um poll do adversário já
   calculou a bandeira, o UPDATE de timeout sobrescrevia o fim da partida
   e liquidava rating/moedas pelo tempo, mesmo com o lance aplicado.
2) O auto-aborto do primeiro lance (20 s) tinha o mesmo problema: um poll
   antigo abortava a partida mesmo depois de o primeiro lance gravado.

Correção: UPDATEs de timeout e do auto-aborto guardados por
`last_move_time` (só valem se a linha não mudou desde a leitura); se a
guarda falha, nada liquida e a resposta relê o estado verdadeiro.
3) O tradutor PostgreSQL só convertia `julianday(...)*1440`; a fila
   ranqueada usa `*86400` e quebraria (500) assim que a DATABASE_URL
   PostgreSQL fosse configurada. Agora qualquer multiplicador traduz.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta54.db python3 tests/test_beta54_audit.py
"""
import json 
import os 
import sys 
import threading 
import time 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
import blueprints .game as game_bp_module # noqa: E402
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
PASSWORD ='Senha@54test'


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


def make_pvp_game (creator ,joiner ,time_control ='180,2'):
    limiter ._requests .clear ()
    created =creator .post ('/game/create',json ={
    'mode':'pvp','time_control':time_control }).get_json ()
    gid =created ['game_id']
    limiter ._requests .clear ()
    joined =joiner .post (f'/game/{gid }/join',json ={}).get_json ()
    return gid ,joined 


alice =register ('race_a')
bob =register ('race_b')

# --- 1) timeout do /state não pode atropelar lance aplicado no limite ----
gid ,joined =make_pvp_game (alice ,bob )
with get_db ()as conn :
    row =conn .execute ("SELECT white_user, black_user FROM games WHERE id = ?",(gid ,)).fetchone ()
white_client =alice if row ['white_user']=='race_a'else bob 
black_client =bob if white_client is alice else alice 
with get_db ()as conn :
    conn .execute (
    "UPDATE games SET white_time = 2, black_time = 60, last_move_time = ?, "
    "history = '[]', turn = 'w' WHERE id = ?",
    (time .time ()-3 ,gid ))

entered =threading .Event ()
release =threading .Event ()
original_check =game_bp_module .check_timeout_fide 


def blocking_check (board ,flagged ):
    entered .set ()
    release .wait (10 )
    return original_check (board ,flagged )


game_bp_module .check_timeout_fide =blocking_check 
result_box ={}


def poll_state ():
    limiter ._requests .clear ()
    result_box ['resp']=black_client .get (f'/game/{gid }/state')


thread =threading .Thread (target =poll_state )
thread .start ()
check (entered .wait (10 ),'poll do adversário calculou a bandeira')
# O lance das brancas é aplicado (commitado) DEPOIS da leitura do poll.
with get_db ()as conn :
    conn .execute (
    "UPDATE games SET fen = 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1', "
    "history = ?, turn = 'b', white_time = 1.9, last_move_time = ? WHERE id = ?",
    (json .dumps ([{'uci':'e2e4','san':'e4','turn':'w',
    'white_time':1.9 ,'black_time':60 }]),time .time (),gid ))
release .set ()
thread .join (15 )
game_bp_module .check_timeout_fide =original_check 

with get_db ()as conn :
    final =conn .execute ("SELECT status, turn FROM games WHERE id = ?",(gid ,)).fetchone ()
    settled =conn .execute (
    "SELECT COUNT(*) AS n FROM game_rating_results WHERE game_id = ?",(gid ,)).fetchone ()['n']
payload =result_box ['resp'].get_json ()
check (final ['status']=='active'and final ['turn']=='b',
f"lance no limite não é atropelado pelo timeout antigo (status={final ['status']})")
check (settled ==0 ,'rating não liquidou no timeout atropelado')
check (payload .get ('status')=='active',
f"resposta do poll mostra a partida ativa (status={payload .get ('status')})")

# --- 2) auto-aborto do primeiro lance não atropela o lance gravado -------
# Beta 62: o join por link recusa quem já está em partida ativa; o cenário
# anterior (gid) continua ativa por desenho, então ela é encerrada aqui
# para o novo pareamento poder entrar.
with get_db ()as conn :
    conn .execute ("UPDATE games SET status = 'finished' WHERE id = ?",(gid ,))
gid2 ,_joined2 =make_pvp_game (alice ,bob )
with get_db ()as conn :
    row2 =conn .execute ("SELECT white_user FROM games WHERE id = ?",(gid2 ,)).fetchone ()
first_client =alice if row2 ['white_user']=='race_a'else bob 
with get_db ()as conn :
    conn .execute (
    "UPDATE games SET last_move_time = ?, history = '[]', turn = 'w' WHERE id = ?",
    (time .time ()-25 ,gid2 ))

entered2 =threading .Event ()
release2 =threading .Event ()
original_abort =game_bp_module .auto_abort_idle_game 


def blocking_abort (conn ,game_id ,history ,turn ,last_move_time ,status ,*args ,**kwargs ):# Beta 121: assinatura ganhou parametros
    entered2 .set ()
    release2 .wait (10 )
    return original_abort (conn ,game_id ,history ,turn ,last_move_time ,status )


game_bp_module .auto_abort_idle_game =blocking_abort 
thread2 =threading .Thread (
target =lambda :first_client .get (f'/game/{gid2 }/state'))
thread2 .start ()
check (entered2 .wait (10 ),'poll calculou o auto-aborto do primeiro lance')
with get_db ()as conn :
    conn .execute (
    "UPDATE games SET fen = 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1', "
    "history = ?, turn = 'b', last_move_time = ? WHERE id = ?",
    (json .dumps ([{'uci':'e2e4','san':'e4','turn':'w'}]),time .time (),gid2 ))
release2 .set ()
thread2 .join (15 )
game_bp_module .auto_abort_idle_game =original_abort 

with get_db ()as conn :
    final2 =conn .execute ("SELECT status FROM games WHERE id = ?",(gid2 ,)).fetchone ()
check (final2 ['status']=='active',
f"primeiro lance gravado não é abortado por poll antigo (status={final2 ['status']})")

# --- 3) bandeira normal no /state continua liquidando uma única vez ------
# Beta 62: encerra a partida do cenário anterior antes do novo join.
with get_db ()as conn :
    conn .execute ("UPDATE games SET status = 'finished' WHERE id = ?",(gid2 ,))
gid3 ,_joined3 =make_pvp_game (alice ,bob )
with get_db ()as conn :
    conn .execute (
    "UPDATE games SET white_time = 1, black_time = 60, last_move_time = ?, "
    "history = '[]', turn = 'w' WHERE id = ?",
    (time .time ()-5 ,gid3 ))
limiter ._requests .clear ()
state3 =alice .get (f'/game/{gid3 }/state').get_json ()
limiter ._requests .clear ()
alice .get (f'/game/{gid3 }/state')
with get_db ()as conn :
    final3 =conn .execute ("SELECT status, winner FROM games WHERE id = ?",(gid3 ,)).fetchone ()
    settled3 =conn .execute (
    "SELECT COUNT(*) AS n FROM game_rating_results WHERE game_id = ?",(gid3 ,)).fetchone ()['n']
check (final3 ['status']=='timeout'and state3 .get ('status')=='timeout',
f"bandeira normal encerra por tempo (status={final3 ['status']})")
check (settled3 ==2 ,f"rating liquidou uma vez por jogador (linhas={settled3 })")

# --- 4) tradução PostgreSQL do julianday com *86400 (fila ranqueada) -----
from core .db_postgres import translate_sql # noqa: E402

for label ,sql ,mult in (
('segundos (fila)',"SELECT CAST((julianday('now') - julianday(queued_at)) * 86400 AS INTEGER) AS queued_seconds FROM ranked_queue",'86400'),
('minutos (perfil)',"SELECT CAST((julianday('now') - julianday(last_simulation)) * 1440 AS INTEGER) AS elapsed FROM classic_profiles",'1440')):
    translated =translate_sql (sql ).sql 
    check ('julianday'not in translated and 'EXTRACT(EPOCH'in translated and f'* {mult }'in translated ,
    f"julianday {label } traduz para EXTRACT(EPOCH...)*{mult }")

    # --- versão -----------------------------------------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.296')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v283')

if errors :
    print (f'\n{len (errors )} falha(s): {errors }')
    sys .exit (1 )
print ('\nBeta 54 OK')
