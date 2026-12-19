"""Beta 62: join por link sem conferir partida ativa; poll da fila pareava
quem já estava jogando; reset não limpava game_aborts.

Bugs reproduzidos antes da correção:

1. ``/game/<id>/join`` era o único caminho PvP que ativava a partida sem
   conferir partida ativa dos dois jogadores (desafio direto, clube e
   revanche já recusavam com 409). Quem já estava em outra partida ativa
   entrava na segunda pelo link e ficava com duas ativas ao mesmo tempo.
   Correção: conferência de partida ativa do criador e do entrante dentro
   da trava por jogo, antes do UPDATE que ativa; recusada, a partida
   continua 'waiting'.
2. ``rematch_waiting_player`` (poll da fila ranqueada) excluía o adversário
   em partida PvP ativa da busca, mas não conferia o próprio jogador.
   Quem enfileirava e entrava numa partida ativa por outro caminho
   continuava com a vaga 'waiting'; o próximo poll pareava os dois e
   criava uma segunda partida ativa. Correção: sem parear enquanto o
   próprio jogador estiver em partida PvP ativa.
3. O reset não limpava ``game_aborts`` (a exclusão já limpa): a contagem
   diária de abandonos sobrevivia a um reinício completo da conta.
   Correção: ``game_aborts`` na lista de limpeza do reset.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta62.db python3 tests/test_beta62_audit.py
"""
import os 
import sys 
import time 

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
PASSWORD ='SenhaBeta62!'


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


def insert_game (game_id ,white ,black ,status ,creator =None ):
    with get_db ()as conn :
        conn .execute ("""
            INSERT INTO games (
                id, white_user, black_user, creator_user, creator_color, game_type,
                time_initial, time_increment, white_time, black_time, last_move_time,
                fen, history, turn, status, rated
            ) VALUES (?, ?, ?, ?, 'random', 'pvp', 180, 2, 180, 180, ?,
                      'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1',
                      '[]', 'w', ?, 0)
        """,(game_id ,white ,black ,creator or white ,time .time (),status ))


def active_games_for (username ):
    with get_db ()as conn :
        rows =conn .execute (
        "SELECT id FROM games WHERE status = 'active' "
        "AND (white_user = ? OR black_user = ?)",
        (username ,username )).fetchall ()
    return [r ['id']for r in rows ]


def count_where (sql ,params =()):
    with get_db ()as conn :
        return conn .execute (sql ,params ).fetchone ()[0 ]


def create_link_game (c ):
    r =c .post ('/game/create',json ={
    'mode':'pvp','time_control':'180,2','color':'random','rated':False })
    limiter ._requests .clear ()
    assert r .status_code ==200 ,(r .status_code ,r .get_json ())
    return r .get_json ()['game_id']


    # --- A: entrar pelo link já em partida ativa criava a segunda ------------
ca =register (client (),'LinkA62')
cb =register (client (),'LinkB62')
cc =register (client (),'LinkC62')
link_gid =create_link_game (ca )
insert_game ('beta62-active-b','LinkB62','LinkC62','active')
r =cb .post (f'/game/{link_gid }/join',json ={})
limiter ._requests .clear ()
check (r .status_code ==409 ,
f'join por link com partida ativa recusado (HTTP {r .status_code })')
check (active_games_for ('LinkB62')==['beta62-active-b'],
'entrante continua só com a partida ativa anterior')
check (count_where ("SELECT status FROM games WHERE id = ?",(link_gid ,))=='waiting',
'partida do link continua esperando jogador')
# Encerrando a partida anterior, o mesmo link entra normalmente.
with get_db ()as conn :
    conn .execute ("UPDATE games SET status = 'finished' WHERE id = 'beta62-active-b'")
r =cb .post (f'/game/{link_gid }/join',json ={})
limiter ._requests .clear ()
check (r .status_code ==200 and r .get_json ().get ('status')=='active',
'join pelo link funciona depois que a partida anterior acaba')

# --- B: criador já em partida ativa também bloqueia o join ----------------
cd =register (client (),'LinkD62')
ce =register (client (),'LinkE62')
link_gid2 =create_link_game (cd )
insert_game ('beta62-active-d','LinkD62','LinkC62','active')
r =ce .post (f'/game/{link_gid2 }/join',json ={})
limiter ._requests .clear ()
check (r .status_code ==409 ,
f'join recusado quando o criador já está em partida ativa (HTTP {r .status_code })')
check (active_games_for ('LinkE62')==[],
'nenhuma partida ativa criada para o entrante no join recusado')

# --- C: poll da fila não pareia quem já está em partida PvP ativa --------
cf =register (client (),'QueueA62')
cg =register (client (),'QueueB62')
with get_db ()as conn :
    for u in ('QueueA62','QueueB62'):
        conn .execute (
        "INSERT INTO user_presence (username, last_seen_at) VALUES (?, CURRENT_TIMESTAMP) "
        "ON CONFLICT(username) DO UPDATE SET last_seen_at = CURRENT_TIMESTAMP",(u ,))
        conn .execute ("""
            INSERT INTO ranked_queue (
                username, rating, min_rating, max_rating, time_control, status,
                game_id, queued_at, heartbeat_at
            ) VALUES (?, 400, 300, 600, '180,2', 'waiting', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,(u ,))
insert_game ('beta62-active-qa','QueueA62','LinkC62','active')
r =cf .get ('/matchmaking/ranked/status')
limiter ._requests .clear ()
check (r .status_code ==200 and r .get_json ().get ('status')=='waiting',
f'poll da fila em partida ativa não pareia (HTTP {r .status_code }, {r .get_json ()})')
check (active_games_for ('QueueA62')==['beta62-active-qa'],
'nenhuma segunda partida criada pelo poll da fila')
check (active_games_for ('QueueB62')==[],
'adversário da fila também não entrou em partida')
# Encerrando a partida ativa, o poll volta a parear normalmente.
with get_db ()as conn :
    conn .execute ("UPDATE games SET status = 'finished' WHERE id = 'beta62-active-qa'")
    conn .execute ("UPDATE ranked_queue SET heartbeat_at = CURRENT_TIMESTAMP, queued_at = CURRENT_TIMESTAMP")
    conn .execute ("UPDATE user_presence SET last_seen_at = CURRENT_TIMESTAMP")
r =cf .get ('/matchmaking/ranked/status')
limiter ._requests .clear ()
check (r .status_code ==200 and r .get_json ().get ('status')=='matched',
'poll da fila pareia depois que a partida ativa acaba')

# --- D: reset limpa game_aborts (a exclusão já limpava) -------------------
ch =register (client (),'ResetAborts62',link_google =False )
with get_db ()as conn :
    conn .execute ("INSERT INTO game_aborts (game_id, username) VALUES ('x1', 'ResetAborts62')")
r =ch .post ('/account/reset',json ={'confirmation':'RESET_ACCOUNT','password':PASSWORD })
limiter ._requests .clear ()
check (r .status_code ==200 ,'reset aceito')
check (count_where ("SELECT COUNT(*) FROM game_aborts WHERE username = 'ResetAborts62'")==0 ,
'reset apaga game_aborts')

# --- E: versão beta62 em config, SW e assets ------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'cache do SW v63')
check (f'?v={ASSET_V}'in read ('templates','index.html','index.html'),f'assets ?v={ASSET_V}')

if errors :
    print (f'\nBeta 62: {len (errors )} falha(s): {errors }')
    sys .exit (1 )
print ('\nBeta 62: tudo certo.')
