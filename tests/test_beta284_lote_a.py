"""Beta 284 (500#219 fechado): matriz farm/oraculo/relogio/analise/selo/restore.

O item 219 pedia, numa prova so, os comportamentos que ficaram
espalhados pelas auditorias das Betas 52-87 e 161: anti-farm do par,
anti-oraculo da analise, relogio (bandeira), analise pura sem 500,
selo (revoga assistido, mantem limpo), restore sem duplicar e
resign/empate com liquidacao unica (zero repetido).

Rode contra um banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta284.db python3 tests/test_beta284_lote_a.py
"""
import json 
import os 
import sys 
import time 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
from core .db import get_db ,revoke_unearned_seals # noqa: E402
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
PASSWORD ="Capybara284!Teste"


def read (*parts ):
    return open (os .path .join (BASE_DIR ,*parts ),encoding ='utf-8').read ()


def check (condition ,label ):
    print (('ok   'if condition else 'FALHA'),label )
    if not condition :
        errors .append (label )


def client ():
    limiter ._requests .clear ()
    return app .test_client ()


def register (c ,username ):
    r =c .post ('/register',json ={'username':username ,'password':PASSWORD })
    assert r .status_code ==200 ,(username ,r .status_code ,r .get_json ())
    limiter ._requests .clear ()
    return r 


def fresh_bot_game (player ,username ,color ='white'):
    with get_db ()as conn :
        conn .execute (
        "UPDATE games SET status = 'aborted', winner = 'aborted' "
        "WHERE status = 'active' AND (white_user = ? OR black_user = ?)",
        (username ,username ))
    limiter ._requests .clear ()
    made =player .post ('/game/create',json ={
    'mode':'bot','bot_number':1 ,'bot_rating':500 ,
    'time_control':'180,2','color':color })
    assert made .status_code ==200 ,(made .status_code ,made .get_json ())
    return made .get_json ()['game_id']


html =read ('templates','index.html','index.html')
game_py =read ('blueprints','game.py')

# --- Versao ------------------------------------------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.296')
check (f'?v={ASSET_V}'in html and '?v=beta283'not in html ,f'assets ?v={ASSET_V}')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v284')

# --- Farm: fator do par (puro) + contagem no banco + zero repetido -----------
from core .rating import _pair_rating_factor ,_pair_settlements_last_day ,settle_pvp_ratings # noqa: E402

check (_pair_rating_factor (0 )==1.0 and _pair_rating_factor (2 )==1.0 ,
'farm: 0-2 liquidacoes do par valem integral')
check (_pair_rating_factor (3 )==0.5 and _pair_rating_factor (5 )==0.5 ,
'farm: 3-5 liquidacoes do par valem metade')
check (_pair_rating_factor (6 )==0.25 and _pair_rating_factor (99 )==0.25 ,
'farm: 6+ liquidacoes do par valem um quarto')
check (_pair_rating_factor ('abc')==1.0 and _pair_rating_factor (-3 )==1.0 ,
'farm: contagem podre vale 0 (defesa em profundidade)')

cw =client ();register (cw ,'lote284w')
cb =client ();register (cb ,'lote284b')
with get_db ()as conn :
    conn .execute (
    "INSERT INTO games (id, white_user, black_user, creator_user, status, game_type, rated, fen, history, turn, time_initial, time_increment, winner) "
    "VALUES ('lote284-farm0', 'lote284w', 'lote284b', 'lote284w', 'checkmate', 'pvp', 1, "
    "'rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2', '[]', 'w', 180, 2, 'white')")
    for i in range (3 ):
        conn .execute (
        "INSERT INTO games (id, white_user, black_user, creator_user, status, game_type, rated, fen, history, turn, time_initial, time_increment, winner) "
        "VALUES (?, 'lote284w', 'lote284b', 'lote284w', 'checkmate', 'pvp', 1, '8/8/8/8/8/8/8/8 w - - 0 1', '[]', 'w', 180, 2, 'white')",
        (f'lote284-prior{i }',))
        conn .execute (
        "INSERT INTO game_rating_results (game_id, username, kind, old_rating, new_rating, delta, phase) "
        "VALUES (?, 'lote284w', 'online', 400, 410, 10, 'calib2')",
        (f'lote284-prior{i }',))
    n_prior =_pair_settlements_last_day (conn ,'lote284-farm0','lote284w','lote284b')
check (n_prior ==3 ,f'farm: banco conta as 3 liquidacoes anteriores do par (veio {n_prior })')
check (_pair_rating_factor (n_prior )==0.5 ,'farm: com 3 anteriores o fator e 0,5')

# Zero repetido: liquidar a mesma partida duas vezes nao muda rating nem duplica registro.
with get_db ()as conn :
    settle_pvp_ratings (conn ,'lote284-farm0','lote284w','lote284b','white')
    row_w1 =dict (conn .execute ("SELECT rating FROM users WHERE username='lote284w'").fetchone ())
    row_b1 =dict (conn .execute ("SELECT rating FROM users WHERE username='lote284b'").fetchone ())
    cnt1 =conn .execute (
    "SELECT COUNT(*) AS n FROM game_rating_results WHERE game_id='lote284-farm0'").fetchone ()['n']
    settle_pvp_ratings (conn ,'lote284-farm0','lote284w','lote284b','white')
    row_w2 =dict (conn .execute ("SELECT rating FROM users WHERE username='lote284w'").fetchone ())
    row_b2 =dict (conn .execute ("SELECT rating FROM users WHERE username='lote284b'").fetchone ())
    cnt2 =conn .execute (
    "SELECT COUNT(*) AS n FROM game_rating_results WHERE game_id='lote284-farm0'").fetchone ()['n']
check (cnt1 ==2 and cnt2 ==2 ,
f'zero repetido: 2 registros (1 por jogador), repetir nao duplica ({cnt1 }/{cnt2 })')
check (row_w1 ==row_w2 and row_b1 ==row_b2 ,
'zero repetido: ratings iguais apos repetir a liquidacao')

# --- Oraculo: conta alternativa nao analisa posicao de partida ativa alheia --
alt =client ();register (alt ,'lote284alt')
target_fen ='rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2'
with get_db ()as conn :
    conn .execute (
    "INSERT INTO games (id, white_user, black_user, creator_user, status, game_type, rated, fen, history, turn, time_initial, time_increment) "
    "VALUES ('lote284-target', 'lote284w', 'lote284b', 'lote284w', 'active', 'pvp', 1, ?, '[]', 'w', 180, 2)",
    (target_fen ,))
limiter ._requests .clear ()
r =alt .post ('/analysis/position',json ={'fen':target_fen })
check (r .status_code ==409 ,
f'oraculo: alternativa bloqueada na analise de partida ativa alheia (veio {r .status_code })')
check ('ORDER BY updated_at DESC LIMIT 200'not in game_py ,
'oraculo: sem janela LIMIT 200 na busca dirigida (guarda estrutural)')

# --- Analise pura: sem 500 com dado podre ------------------------------------
from core .analysis import expected_white # noqa: E402
from core .engine import categorize_time_control # noqa: E402

try :
    cat =categorize_time_control ('abc',None )
    cat_ok =isinstance (cat ,str )
except Exception :
    cat_ok =False 
check (cat_ok ,'analise: categorize_time_control com texto/None nao derruba')
try :
    ew =expected_white (cp_white =120 )
    ew_ok =isinstance (ew ,float )and 0.0 <=ew <=100.0 
except Exception :
    ew_ok =False 
check (ew_ok ,'analise: expected_white normal devolve probabilidade valida (0-100)')
try :
    ew_big =expected_white (mate_white =10 **30 )
    big_ok =isinstance (ew_big ,float )and 0.0 <=ew_big <=100.0 
except Exception :
    big_ok =False 
check (big_ok ,'analise: expected_white com mate gigante nao estoura')

# --- Selo: assistido revoga, limpo mantem ------------------------------------
from core .constants import SEAL_WINS_REQUIRED # noqa: E402

with get_db ()as conn :
    conn .execute ("INSERT OR IGNORE INTO achievements (username, seal) VALUES ('lote284w', 'S284A')")
    conn .execute ("INSERT OR IGNORE INTO achievements (username, seal) VALUES ('lote284w', 'S284L')")
    for i in range (SEAL_WINS_REQUIRED ):
        conn .execute (
        "INSERT INTO games (id, white_user, black_user, creator_user, game_type, bot_seal, status, winner, assisted, restored) "
        "VALUES (?, 'lote284w', 'bot', 'lote284w', 'bot', 'S284A', 'checkmate', 'white', 1, 0)",
        (f'lote284-sealA{i }',))
        conn .execute (
        "INSERT INTO games (id, white_user, black_user, creator_user, game_type, bot_seal, status, winner, assisted, restored) "
        "VALUES (?, 'lote284w', 'bot', 'lote284w', 'bot', 'S284L', 'checkmate', 'white', 0, 0)",
        (f'lote284-sealL{i }',))
    revoke_unearned_seals (conn )
    kept_a =conn .execute (
    "SELECT 1 FROM achievements WHERE username='lote284w' AND seal='S284A'").fetchone ()
    kept_l =conn .execute (
    "SELECT 1 FROM achievements WHERE username='lote284w' AND seal='S284L'").fetchone ()
check (kept_a is None ,'selo: so vitorias assistidas -> selo revogado')
check (kept_l is not None ,'selo: vitorias limpas -> selo mantido')

# --- Restore: primeiro entra, segundo com partida ativa e 409 ----------------
rest =client ();register (rest ,'lote284r')
limiter ._requests .clear ()
r1 =rest .post ('/game/restore',json ={
'history':['e2e4','e7e5'],'bot_number':1 ,'time_control':'180,2',
'color':'white','white_time':180 ,'black_time':180 })
check (r1 .status_code ==200 ,
f'restore: primeiro restore valido entra (veio {r1 .status_code } {r1 .get_json ()})')
limiter ._requests .clear ()
r2 =rest .post ('/game/restore',json ={
'history':['e2e4','e7e5'],'bot_number':1 ,'time_control':'180,2',
'color':'white','white_time':180 ,'black_time':180 })
check (r2 .status_code ==409 ,
f'restore: segundo restore com partida ativa e 409 (veio {r2 .status_code })')
with get_db ()as conn :
    n_active =conn .execute (
    "SELECT COUNT(*) AS n FROM games WHERE status='active' AND restored=1 "
    "AND (white_user='lote284r' OR black_user='lote284r')").fetchone ()['n']
check (n_active ==1 ,f'restore: exatamente 1 partida restaurada ativa (veio {n_active })')

# --- Relogio: bandeira do bot via claim_timeout paga uma vez ------------------
player =client ();register (player ,'lote284p')
LEGAL12 =['e2e4','e7e5','g1f3','b8c6','f1b5','a7a6',
'b5a4','g8f6','e1g1','f8e7','f1e1','b7b5']
LEGAL12_FEN ='r1bqk2r/2ppbppp/p1n2n2/1p2p3/B3P3/5N2/PPPP1PPP/RNBQR1K1 w kq - 0 7'
LEGAL12_HISTORY =json .dumps (
[{'uci':u ,'san':u ,'turn':'w'if i %2 ==0 else 'b'}for i ,u in enumerate (LEGAL12 )])
gid_clock =fresh_bot_game (player ,'lote284p',color ='black')
with get_db ()as conn :
    conn .execute (
    "UPDATE games SET fen = ?, history = ?, turn = 'w', white_time = -1, "# Beta 295: bandeira ja caida; ausencia nao derruba bot
    "black_time = 60, last_move_time = ? WHERE id = ?",
    (LEGAL12_FEN ,LEGAL12_HISTORY ,time .time ()-5 ,gid_clock ))
limiter ._requests .clear ()
claimed =player .post (f'/game/{gid_clock }/claim_timeout',json ={})
check (claimed .status_code ==200 and (claimed .get_json ()or {}).get ('winner')=='black',
'relogio: claim_timeout reconhece a bandeira do bot')
with get_db ()as conn :
    coins_rows =conn .execute (
    "SELECT amount FROM game_coin_awards WHERE game_id = ? AND username = 'lote284p'",
    (gid_clock ,)).fetchall ()
check (len (coins_rows )==1 and coins_rows [0 ]['amount']>0 ,
'relogio: vitoria por tempo paga moedas uma vez')
limiter ._requests .clear ()
claimed2 =player .post (f'/game/{gid_clock }/claim_timeout',json ={})
with get_db ()as conn :
    coins_rows2 =conn .execute (
    "SELECT amount FROM game_coin_awards WHERE game_id = ? AND username = 'lote284p'",
    (gid_clock ,)).fetchall ()
check (claimed2 .status_code <500 and len (coins_rows2 )==1 
and coins_rows2 [0 ]['amount']==coins_rows [0 ]['amount'],
f'relogio: repetir claim nao duplica moedas (status {claimed2 .status_code }, linhas {len (coins_rows2 )})')

# --- Resign/empate: rei pelado vira empate, cancelar nao propoe, repetir nao paga de novo
BARE_BLACK_KING ='4k3/1R6/8/6P1/3P4/4PP2/P1PPP3/RNBQKBN1 w Q - 1 17'
BARE_HISTORY =json .dumps ([{'uci':u ,'san':u ,'turn':'w'if i %2 ==0 else 'b'}
for i ,u in enumerate (['h2h4','g7g5','h4g5','c7c5','h1h7','e7e5','h7h8','e5e4','h8g8','c5c4','g8f8','e8e7','f8d8','c4c3','d8c8','f7f5','c8b8','f5f4','b8a8','e4e3','b2c3','d7d6','a8a7','d6d5','f2e3','f4f3','a7b7','e7f8','g2f3','d5d4','c3d4','f8e8'])])
gid_resign =fresh_bot_game (player ,'lote284p',color ='white')
with get_db ()as conn :
    conn .execute ("UPDATE games SET fen = ?, history = ?, turn = 'w' WHERE id = ?",
    (BARE_BLACK_KING ,BARE_HISTORY ,gid_resign ))
limiter ._requests .clear ()
resigned =player .post (f'/game/{gid_resign }/resign',json ={})
payload =resigned .get_json ()or {}
check (payload .get ('winner')=='draw',
f'resign: contra rei pelado vira empate (winner={payload .get ("winner")})')
with get_db ()as conn :
    draw_coins =conn .execute (
    "SELECT amount FROM game_coin_awards WHERE game_id = ? AND username = 'lote284p'",
    (gid_resign ,)).fetchall ()
check (len (draw_coins )==1 and draw_coins [0 ]['amount']>0 ,
'resign: empate paga moedas do empate uma vez')
limiter ._requests .clear ()
resigned2 =player .post (f'/game/{gid_resign }/resign',json ={})
with get_db ()as conn :
    draw_coins2 =conn .execute (
    "SELECT amount FROM game_coin_awards WHERE game_id = ? AND username = 'lote284p'",
    (gid_resign ,)).fetchall ()
check (resigned2 .status_code <500 and len (draw_coins2 )==1 ,
f'resign: repetir nao duplica moedas (status {resigned2 .status_code }, linhas {len (draw_coins2 )})')

gid_draw =fresh_bot_game (player ,'lote284p',color ='white')
limiter ._requests .clear ()
player .post (f'/game/{gid_draw }/draw_offer',json ={'action':'cancel'})
with get_db ()as conn :
    offers =conn .execute (
    "SELECT draw_offer_count, status FROM games WHERE id = ?",(gid_draw ,)).fetchone ()
check (offers ['draw_offer_count']in (0 ,None )and offers ['status']=='active',
'empate: cancel contra bot nao consome proposta nem encerra')

print ()
if errors :
    print (f'{len (errors )} FALHA(S):')
    for e in errors :
        print (' -',e )
    sys .exit (1 )
print ('todas as checagens do item 219 passaram')
