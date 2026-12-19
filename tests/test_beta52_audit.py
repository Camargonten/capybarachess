"""Beta 52: rating ranqueado liquidava nunca + histórico corrompido -> 500.

Bugs profundos reproduzidos antes da correção:
1) Conta nova nascia com calibrated=0 e a calibração 1 está desligada
   (CALIBRATION_ENABLED=False), então settle_pvp_ratings nunca liquidava
   partida ranqueada: rating congelado em 400, zero linhas em
   game_rating_results. Correção: sem portão na liquidação, cadastro e
   Google nascem calibrated=1, boot marca os antigos (base = rating atual).
2) Histórico divergente do FEN derrubava /move, /claim_draw,
   /claim_timeout e /draw_offer com HTTP 500 (o /state já era tolerante
   desde a Beta 44). Correção: _safe_board cai para o FEN; takeback com
   registro podre responde 400 tratável.
3) Desistência automática ao entrar na fila ranqueada não aplicava a
   regra do mate impossível (premio quem abandonava contra rei pelado).

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta52.db python3 tests/test_beta52_audit.py
"""
import json 
import os 
import sys 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
from core .db import get_db ,init_db # noqa: E402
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
PASSWORD ='Senha@52test'


def check (condition ,label ):
    print (('ok   'if condition else 'FALHA'),label )
    if not condition :
        errors .append (label )


def read (*parts ):
    return open (os .path .join (BASE_DIR ,*parts ),encoding ='utf-8').read ()


def client ():
    limiter ._requests .clear ()
    return app .test_client ()


    # --- 1) rating ranqueado liquida para contas novas -------------------------
alice ,bob =client (),client ()
check (alice .post ('/register',json ={'username':'alice52','password':PASSWORD }).status_code ==200 ,'registra alice52')
check (bob .post ('/register',json ={'username':'bob52','password':PASSWORD }).status_code ==200 ,'registra bob52')
with get_db ()as conn :
    rows ={r ['username']:dict (r )for r in conn .execute (
    "SELECT username, calibrated FROM users WHERE username IN ('alice52', 'bob52')").fetchall ()}
    conn .execute ("UPDATE users SET google_sub = 'g52a' WHERE username = 'alice52'")
    conn .execute ("UPDATE users SET google_sub = 'g52b' WHERE username = 'bob52'")
check (rows ['alice52']['calibrated']==1 and rows ['bob52']['calibrated']==1 ,
'conta nova nasce calibrated=1')

limiter ._requests .clear ()
created =alice .post ('/game/create',json ={'mode':'pvp','rated':True ,'time_control':'180,2','color':'white'})
gid =created .get_json ()['game_id']
check (bob .post (f'/game/{gid }/join',json ={}).status_code ==200 ,'bob entra na ranqueada')
st52 =alice .get (f'/game/{gid }/state').get_json ()
(alice if st52 .get ('white_user')=='alice52'else bob ).post (f'/game/{gid }/move',json ={'move':'e2e4'})# Beta 131
limiter ._requests .clear ()
resigned =alice .post (f'/game/{gid }/resign',json ={})
check (resigned .status_code ==200 and resigned .get_json ()['rating_change']!=0 ,
'desistência liquida rating na hora')
with get_db ()as conn :
    ratings ={r ['username']:r ['rating']for r in conn .execute (
    "SELECT username, rating FROM users WHERE username IN ('alice52', 'bob52')").fetchall ()}
    settled =conn .execute (
    "SELECT COUNT(*) AS n FROM game_rating_results WHERE game_id = ?",(gid ,)).fetchone ()['n']
check (settled ==2 ,'game_rating_results tem os dois jogadores')
check (ratings ['bob52']>400 and ratings ['alice52']<400 ,
f"vencedor sobe e perdedor desce ({ratings })")

# Liquidação única: repetir o fim não mexe de novo no rating nem nas moedas.
with get_db ()as conn :
    coins_before =conn .execute ("SELECT coins FROM users WHERE username = 'bob52'").fetchone ()['coins']
limiter ._requests .clear ()
again =alice .post (f'/game/{gid }/resign',json ={})
check (again .status_code ==400 ,'segunda desistência é recusada (partida encerrada)')
with get_db ()as conn :
    ratings_after ={r ['username']:r ['rating']for r in conn .execute (
    "SELECT username, rating FROM users WHERE username IN ('alice52', 'bob52')").fetchall ()}
    coins_after =conn .execute ("SELECT coins FROM users WHERE username = 'bob52'").fetchone ()['coins']
check (ratings_after ==ratings and coins_after ==coins_before ,'nada liquida duas vezes')

# --- 1b) boot marca conta antiga calibrated=0 ------------------------------
with get_db ()as conn :
    conn .execute (
    "INSERT INTO users (username, password, coins, rating, calibrated, calib_base_rating) VALUES ('legado52', 'x', 100, 700, 0, 0)")
    # Beta 112 (#217): cura legada é migração única — simula base
    # anterior à Beta 112 (sem o marcador) para ela rodar no boot.
    conn .execute ("DELETE FROM schema_migrations WHERE version = 'beta112_calibration_curas_v1'")
init_db ()
with get_db ()as conn :
    legacy =conn .execute (
    "SELECT calibrated, calib_base_rating FROM users WHERE username = 'legado52'").fetchone ()
check (legacy ['calibrated']==1 and legacy ['calib_base_rating']==700 ,
'boot marca calibrated=1 com base no rating atual')

# --- 2) histórico corrompido não responde 500 ------------------------------
CORRUPT =json .dumps ([
{'uci':'e2e5','san':'e5','turn':'w'},# ilegal já no primeiro lance
{'uci':'e7e5','san':'e5','turn':'b'},
{'uci':'g1f3','san':'Nf3','turn':'w'},
])


def bot_game ():
# Não acumular partidas ativas (o limite de criação é 3).
    with get_db ()as conn :
        conn .execute (
        "UPDATE games SET status = 'aborted', winner = 'aborted' "
        "WHERE status = 'active' AND (white_user = 'alice52' OR black_user = 'alice52')")
    limiter ._requests .clear ()
    made =alice .post ('/game/create',json ={
    'mode':'bot','bot_number':1 ,'bot_rating':500 ,
    'time_control':'180,2','color':'white'})
    game_id =made .get_json ()['game_id']
    with get_db ()as conn :
        conn .execute ("UPDATE games SET history = ? WHERE id = ?",(CORRUPT ,game_id ))
    return game_id 


g =bot_game ();limiter ._requests .clear ()
r =alice .post (f'/game/{g }/takeback',json ={'action':'request'})
check (r .status_code ==400 ,f'takeback com histórico podre é 400 tratável (veio {r .status_code })')

g =bot_game ();limiter ._requests .clear ()
r =alice .post (f'/game/{g }/claim_draw',json ={})
check (r .status_code <500 ,f'claim_draw com histórico podre não é 500 (veio {r .status_code })')

g =bot_game ();limiter ._requests .clear ()
r =alice .post (f'/game/{g }/claim_timeout',json ={})
check (r .status_code <500 ,f'claim_timeout com histórico podre não é 500 (veio {r .status_code })')

g =bot_game ();limiter ._requests .clear ()
r =alice .post (f'/game/{g }/draw_offer',json ={'action':'offer'})
check (r .status_code <500 ,f'draw_offer com histórico podre não é 500 (veio {r .status_code })')

g =bot_game ();limiter ._requests .clear ()
r =alice .post (f'/game/{g }/move',json ={'move':'e2e4'})
check (r .status_code <500 ,f'move com histórico podre não é 500 (veio {r .status_code })')

g =bot_game ();limiter ._requests .clear ()
r =alice .get (f'/game/{g }/state')
check (r .status_code ==200 ,'state com histórico podre segue 200')

# --- 3) fila ranqueada: desistência automática contra rei pelado é empate --
# Beta 62: o join por link recusa quando um dos dois já está em partida
# ativa (a do bot_game anterior seguia ativa para a alice); o teste encerra
# as ativas dela antes, como o bot_game já fazia.
with get_db ()as conn :
    conn .execute (
    "UPDATE games SET status = 'aborted', winner = 'aborted' "
    "WHERE status = 'active' AND (white_user = 'alice52' OR black_user = 'alice52')")
limiter ._requests .clear ()
made =alice .post ('/game/create',json ={'mode':'pvp','rated':True ,'time_control':'180,2','color':'white'})
gid2 =made .get_json ()['game_id']
bob .post (f'/game/{gid2 }/join',json ={})
with get_db ()as conn :
    conn .execute (
    "UPDATE games SET fen = '4k3/8/8/8/8/8/8/4K3 w - - 0 1', history = '[]' WHERE id = ?",(gid2 ,))
limiter ._requests .clear ()
queued =alice .post ('/matchmaking/ranked/join',json ={'time_control':'180,2','confirm_resign_active_pvp':True })  # Ciclo 5: confirmacao explicita
check (queued .status_code ==200 ,'alice entra na fila ranqueada')
with get_db ()as conn :
    old =conn .execute ("SELECT status, winner FROM games WHERE id = ?",(gid2 ,)).fetchone ()
check (old ['winner']=='draw'and old ['status']in ('resigned','insufficient_material'),# Beta 115: terminal liquida pelo tabuleiro
f"abandono contra rei pelado vira empate (winner={old ['winner']})")

# --- versão -----------------------------------------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v63')
check (f'?v={ASSET_V}'in read ('templates','index.html','index.html'),'assets na versão beta52')

if errors :
    print (f'\n{len (errors )} falha(s): {errors }')
    sys .exit (1 )
print ('\nbeta52 ok')
