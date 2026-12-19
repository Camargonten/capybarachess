"""Beta 53: resgate do bot no /state terminava a partida sem liquidar.

Bugs profundos reproduzidos antes da correção:
1) No /state, se o lance de resgate do bot encerra a partida (mate,
   afogamento...), o UPDATE gravava FEN/histórico mas mantinha
   status='active': nada era liquidado (moedas/missões/rating) e a
   partida ficava travada numa posição terminal até desistência manual.
2) Vitória por tempo do bot (bandeira do bot no /state e no
   /claim_timeout) liquidava missões/rating mas não pagava as moedas da
   vitória nem contava o selo, diferente do fim pelo /move.
3) /draw_offer contra bot ignorava o `action`: 'cancel'/'decline'
   avaliavam uma proposta nova (e podiam aceitar) em vez de não fazer nada.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta53.db python3 tests/test_beta53_audit.py
"""
import json 
import os 
import sys 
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
PASSWORD ='Senha@53test'


def check (condition ,label ):
    print (('ok   'if condition else 'FALHA'),label )
    if not condition :
        errors .append (label )


def read (*parts ):
    return open (os .path .join (BASE_DIR ,*parts ),encoding ='utf-8').read ()


def client ():
    limiter ._requests .clear ()
    return app .test_client ()


def fresh_bot_game (player ,color ='white',time_control ='180,2'):
    with get_db ()as conn :
        conn .execute (
        "UPDATE games SET status = 'aborted', winner = 'aborted' "
        "WHERE status = 'active' AND (white_user = ? OR black_user = ?)",
        ('alice53','alice53'))
    limiter ._requests .clear ()
    made =player_client .post ('/game/create',json ={
    'mode':'bot','bot_number':1 ,'bot_rating':500 ,
    'time_control':time_control ,'color':color })
    return made .get_json ()['game_id']


player_client =client ()
check (player_client .post ('/register',json ={'username':'alice53','password':PASSWORD }).status_code ==200 ,
'registra alice53')

# --- 1) resgate do bot que dá mate encerra e liquida a partida -------------
gid =fresh_bot_game (player_client ,color ='white')
FOOLS_BEFORE_MATE ='rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq - 0 2'
FOOLS_HISTORY =json .dumps ([
{'uci':'f2f3','san':'f3','turn':'w'},
{'uci':'e7e5','san':'e5','turn':'b'},
{'uci':'g2g4','san':'g4','turn':'w'},
])
with get_db ()as conn :
    conn .execute (
    "UPDATE games SET fen = ?, history = ?, turn = 'b', last_move_time = ? WHERE id = ?",
    (FOOLS_BEFORE_MATE ,FOOLS_HISTORY ,time .time ()-30 ,gid ))

original_bot_move =game_bp_module .get_bot_move_fide 
game_bp_module .get_bot_move_fide =lambda board ,rating ,remaining_time =None :('d8h4',100 )
try :
    limiter ._requests .clear ()
    state =player_client .get (f'/game/{gid }/state')
finally :
    game_bp_module .get_bot_move_fide =original_bot_move 

check (state .status_code ==200 ,'state responde no resgate')
payload =state .get_json ()
check (payload ['status']=='checkmate'and payload ['winner']=='black',
f"resgate com mate encerra a partida na resposta (status={payload .get ('status')}, winner={payload .get ('winner')})")
with get_db ()as conn :
    row =conn .execute ("SELECT status, winner FROM games WHERE id = ?",(gid ,)).fetchone ()
    settled =conn .execute (
    "SELECT COUNT(*) AS n FROM game_result_settlements WHERE game_id = ? AND kind = 'bot_missions'",
    (gid ,)).fetchone ()['n']
check (row ['status']=='checkmate'and row ['winner']=='black',
f"banco fica encerrado após o mate do resgate (status={row ['status']})")
check (settled ==1 ,'missões liquidaram uma vez no resgate')

# --- 2a) bandeira do bot no /state paga moedas da vitória ------------------
gid2 =fresh_bot_game (player_client ,color ='black')
# Beta 135 (500#133): historico legal de 12 meios-lances que replaya ate
# o FEN (antes: e2e4 repetido + FEN pelado divergente nao pagava moeda).
LEGAL12 =['e2e4','e7e5','g1f3','b8c6','f1b5','a7a6',
'b5a4','g8f6','e1g1','f8e7','f1e1','b7b5']
LEGAL12_FEN ='r1bqk2r/2ppbppp/p1n2n2/1p2p3/B3P3/5N2/PPPP1PPP/RNBQR1K1 w kq - 0 7'
LEGAL12_HISTORY =json .dumps ([{'uci':u ,'san':u ,'turn':'w'if i %2 ==0 else 'b'}
for i ,u in enumerate (LEGAL12 )])
with get_db ()as conn :
    conn .execute (
    "UPDATE games SET fen = ?, history = ?, "
    "turn = 'w', white_time = -1, black_time = 60, last_move_time = ? WHERE id = ?",# Beta 295: bandeira ja caida (ausencia nao derruba bot)
    (LEGAL12_FEN ,LEGAL12_HISTORY ,time .time ()-5 ,gid2 ))
limiter ._requests .clear ()
state2 =player_client .get (f'/game/{gid2 }/state')
payload2 =state2 .get_json ()
check (payload2 ['status']=='timeout'and payload2 ['winner']=='black',
f"bandeira do bot encerra por tempo (status={payload2 .get ('status')}, winner={payload2 .get ('winner')})")
with get_db ()as conn :
    coins =conn .execute (
    "SELECT amount FROM game_coin_awards WHERE game_id = ? AND username = 'alice53'",
    (gid2 ,)).fetchone ()
check (coins is not None and coins ['amount']>0 ,
f"vitória por tempo do bot paga moedas (coins={dict (coins )if coins else None })")

# --- 2b) bandeira do bot no /claim_timeout paga moedas ----------------------
gid3 =fresh_bot_game (player_client ,color ='black')
with get_db ()as conn :
    conn .execute (
    "UPDATE games SET fen = ?, history = ?, "
    "turn = 'w', white_time = -1, black_time = 60, last_move_time = ? WHERE id = ?",# Beta 295: bandeira ja caida (ausencia nao derruba bot)
    (LEGAL12_FEN ,LEGAL12_HISTORY ,time .time ()-5 ,gid3 ))
limiter ._requests .clear ()
claimed =player_client .post (f'/game/{gid3 }/claim_timeout',json ={})
check (claimed .status_code ==200 and claimed .get_json ().get ('winner')=='black',
'claim_timeout reconhece a bandeira do bot')
with get_db ()as conn :
    coins3 =conn .execute (
    "SELECT amount FROM game_coin_awards WHERE game_id = ? AND username = 'alice53'",
    (gid3 ,)).fetchone ()
check (coins3 is not None and coins3 ['amount']>0 ,
f"claim_timeout paga moedas da vitória (coins={dict (coins3 )if coins3 else None })")

# --- 3) draw_offer contra bot com action != offer não propõe nada ----------
gid4 =fresh_bot_game (player_client ,color ='white')
limiter ._requests .clear ()
cancelled =player_client .post (f'/game/{gid4 }/draw_offer',json ={'action':'cancel'})
with get_db ()as conn :
    offers =conn .execute (
    "SELECT draw_offer_count, status FROM games WHERE id = ?",(gid4 ,)).fetchone ()
check (offers ['draw_offer_count']in (0 ,None )and offers ['status']=='active',
f"cancel contra bot não consome proposta (count={offers ['draw_offer_count']}, status={offers ['status']})")

# --- versão -----------------------------------------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v63')

if errors :
    print (f'\n{len (errors )} falha(s): {errors }')
    sys .exit (1 )
print ('\nBeta 53 OK')
