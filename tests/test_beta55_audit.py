"""Beta 55: fins de partida que a Beta 53 não alcançou.

Bugs profundos reproduzidos antes da correção:
1) /resign usava o construtor estrito board_from_game_state: com histórico
   divergente do FEN, desistir contra bot com rei pelado liquidava como
   DERROTA (vitória do bot) em vez de empate — rating, missões e moedas
   errados. E mesmo virando empate, as moedas do empate não eram pagas.
2) /move com o relógio do próprio jogador estourado antes do lance, contra
   bot com rei pelado (empate por material insuficiente), liquidava
   missões/rating sem pagar as moedas do empate — a Beta 53 corrigiu
   /state e /claim_timeout, este caminho ficou. A resposta também não
   trazia earned_coins.
Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta55.db python3 tests/test_beta55_audit.py
"""
import json 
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
PASSWORD ='Senha@55test'


def read (*parts ):
    return open (os .path .join (BASE_DIR ,*parts ),encoding ='utf-8').read ()


def check (condition ,label ):
    print (('ok   'if condition else 'FALHA'),label )
    if not condition :
        errors .append (label )


def client ():
    limiter ._requests .clear ()
    return app .test_client ()


def fresh_bot_game (player ,color ='white',time_control ='180,2'):
    with get_db ()as conn :
        conn .execute (
        "UPDATE games SET status = 'aborted', winner = 'aborted' "
        "WHERE status = 'active' AND (white_user = ? OR black_user = ?)",
        ('alice55','alice55'))
    limiter ._requests .clear ()
    made =player .post ('/game/create',json ={
    'mode':'bot','bot_number':1 ,'bot_rating':500 ,
    'time_control':time_control ,'color':color })
    return made .get_json ()['game_id']


player_client =client ()
check (player_client .post ('/register',json ={'username':'alice55','password':PASSWORD }).status_code ==200 ,
'registra alice55')

# Beta 135 (500#133): o bot (pretas) fica com o rei pelado numa partida
# legal de verdade — as brancas capturam todo o material preto e o
# historico replaya ate o FEN (antes: reis pelados + historico vazio nao
# pagava moeda). Desistir/estourar o relogio segue empate FIDE porque o
# adversario (pretas) nao tem como dar mate.
BARE_BLACK_KING ='4k3/1R6/8/6P1/3P4/4PP2/P1PPP3/RNBQKBN1 w Q - 1 17'
BARE_HISTORY =json .dumps ([{'uci':u ,'san':u ,'turn':'w'if i %2 ==0 else 'b'}
for i ,u in enumerate (['h2h4','g7g5','h4g5','c7c5','h1h7','e7e5','h7h8','e5e4','h8g8','c5c4','g8f8','e8e7','f8d8','c4c3','d8c8','f7f5','c8b8','f5f4','b8a8','e4e3','b2c3','d7d6','a8a7','d6d5','f2e3','f4f3','a7b7','e7f8','g2f3','d5d4','c3d4','f8e8'])])

# --- A) resign contra bot com rei pelado vira empate e paga o empate -------
gid =fresh_bot_game (player_client ,color ='white')
with get_db ()as conn :
    conn .execute (
    "UPDATE games SET fen = ?, history = ?, turn = 'w' WHERE id = ?",
    (BARE_BLACK_KING ,BARE_HISTORY ,gid ))
limiter ._requests .clear ()
resigned =player_client .post (f'/game/{gid }/resign',json ={})
payload =resigned .get_json ()or {}
check (payload .get ('winner')=='draw',
f"resign contra rei pelado vira empate (winner={payload .get ('winner')})")
with get_db ()as conn :
    coins =conn .execute (
    "SELECT amount FROM game_coin_awards WHERE game_id = ? AND username = 'alice55'",
    (gid ,)).fetchone ()
check (coins is not None and coins ['amount']>0 ,
f"empate por resign paga moedas do empate (coins={dict (coins )if coins else None })")
check (payload .get ('earned_coins',0 )>0 ,
f"resposta do resign traz earned_coins (earned_coins={payload .get ('earned_coins')})")

# --- B) relógio estourado no /move contra bot com rei pelado ----------------
gid2 =fresh_bot_game (player_client ,color ='white')
with get_db ()as conn :
    conn .execute (
    "UPDATE games SET fen = ?, history = ?, turn = 'w', white_time = 1, "
    "black_time = 60, last_move_time = ? WHERE id = ?",
    (BARE_BLACK_KING ,BARE_HISTORY ,time .time ()-10 ,gid2 ))
limiter ._requests .clear ()
moved =player_client .post (f'/game/{gid2 }/move',json ={'move':'e1e2'})
payload2 =moved .get_json ()or {}
check (payload2 .get ('winner')=='draw',
f"estourar o relógio contra rei pelado vira empate (winner={payload2 .get ('winner')}, status={payload2 .get ('status')})")
with get_db ()as conn :
    coins2 =conn .execute (
    "SELECT amount FROM game_coin_awards WHERE game_id = ? AND username = 'alice55'",
    (gid2 ,)).fetchone ()
check (coins2 is not None and coins2 ['amount']>0 ,
f"empate no /move paga moedas do empate (coins={dict (coins2 )if coins2 else None })")
check (payload2 .get ('earned_coins',0 )>0 ,
f"resposta do /move traz earned_coins (earned_coins={payload2 .get ('earned_coins')})")

# --- versão -----------------------------------------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v63')

if errors :
    print (f'\n{len (errors )} falha(s): {errors }')
    sys .exit (1 )
print ('\nBeta 55 OK')
