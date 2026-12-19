"""Beta 81: regressões da Beta 80 achadas na varredura inicial da rodada.

Bugs reproduzidos antes da correção:

1. O aceite de revanche (`/game/rematch/respond`) respondia HTTP 500
   sempre: o comentário da Beta 80 ficou na mesma linha do último
   parâmetro do INSERT e engoliu o `time.time()` — 10 placeholders,
   9 valores (sqlite3.ProgrammingError). A suíte da Beta 60 pegava
   (5 falhas), mas a Beta 80 foi embalada sem ZIP e sem rerodar a
   suíte inteira depois das últimas edições.
2. `_safe_float` (game.py) não capturava OverflowError: `float()` de
   inteiro gigante estoura OverflowError, mesma classe que a Beta 80
   corrigiu nas cópias de `_safe_int` mas deixou passar nesta.
3. `/auth/me` devolvia `calibration_games`/`display_name_changes`
   crus: texto corrompido no banco ia para o cliente (`or 0` só troca
   NULL/vazio), enquanto coins/rating já eram saneados.
4. O aceite de presente tentava só 3 escritas guardadas do inventário
   antes do último recurso sem guarda; sob disputa com o promo no
   PostgreSQL, 3 colisões eram plausíveis. Agora 10 tentativas.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta81.db python3 tests/test_beta81_audit.py
"""
import os 
import sys 
import time 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
import blueprints .game as game_mod # noqa: E402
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
PASSWORD ='senha-beta81'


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


def insert_game (game_id ,white ,black ,time_initial =180 ,time_increment =2 ):
    with get_db ()as conn :
        conn .execute ("""
            INSERT INTO games (
                id, white_user, black_user, creator_user, creator_color, game_type,
                time_initial, time_increment, white_time, black_time, last_move_time,
                fen, history, turn, status, rated, winner
            ) VALUES (?, ?, ?, ?, 'random', 'pvp', ?, ?, ?, ?, ?,
                      'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1',
                      '[]', 'w', 'finished', 0, 'white')
        """,(game_id ,white ,black ,white ,time_initial ,time_increment ,
        time_initial ,time_initial ,time .time ()))


def rematch_request (c ,game_id ):
    r =c .post (f'/game/{game_id }/rematch',json ={})
    assert r .status_code ==200 ,(r .status_code ,r .get_json ())
    limiter ._requests .clear ()
    with get_db ()as conn :
        row =conn .execute (
        "SELECT id FROM rematch_requests WHERE game_id = ? "
        "ORDER BY id DESC LIMIT 1",(game_id ,)).fetchone ()
    return row ['id']


def rematch_respond (c ,request_id ,accept =True ):
    r =c .post ('/game/rematch/respond',
    json ={'request_id':request_id ,'accept':accept })
    limiter ._requests .clear ()
    return r 


    # --- A: aceite normal de revanche (o caminho do HTTP 500 da Beta 80) -------
ca =register (client (),'RematchA81')
cb =register (client (),'RematchB81')
insert_game ('beta81-finished-a','RematchA81','RematchB81')
req_id =rematch_request (cb ,'beta81-finished-a')# B pede, A responde
r =rematch_respond (ca ,req_id ,accept =True )
check (r .status_code ==200 and r .get_json ().get ('game_id'),
f'aceite normal de revanche cria a partida (HTTP {r .status_code })')
new_game_id =r .get_json ().get ('game_id')if r .status_code ==200 else None 
with get_db ()as conn :
    row =conn .execute (
    "SELECT status, white_time, black_time, last_move_time, time_initial "
    "FROM games WHERE id = ?",(new_game_id ,)).fetchone ()if new_game_id else None 
check (row is not None and row ['status']=='active'
and float (row ['white_time'])==180.0 and float (row ['black_time'])==180.0 
and row ['last_move_time']is not None ,
'revanche nasce ativa com relógios e last_move_time preenchidos')
r =rematch_respond (ca ,req_id ,accept =True )
check (r .status_code ==404 ,
f'resposta duplicada ao mesmo pedido recusada (HTTP {r .status_code })')

# --- B: relógios corrompidos da partida original não derrubam o aceite -----
cc =register (client (),'RematchC81')
cd =register (client (),'RematchD81')
insert_game ('beta81-finished-b','RematchC81','RematchD81',
time_initial ='abc',time_increment ='xyz')
req_b =rematch_request (cd ,'beta81-finished-b')
r =rematch_respond (cc ,req_b ,accept =True )
check (r .status_code ==200 and r .get_json ().get ('game_id'),
f'aceite com relógio corrompido não derruba (HTTP {r .status_code })')

# --- B2: relógio negativo corrompido vira revanche sem tempo negativo -----
cg2 =register (client (),'RematchG81')
ch2 =register (client (),'RematchH81')
insert_game ('beta81-finished-b2','RematchG81','RematchH81',
time_initial =-30 ,time_increment =-5 )
req_b2 =rematch_request (ch2 ,'beta81-finished-b2')
r =rematch_respond (cg2 ,req_b2 ,accept =True )
check (r .status_code ==200 and r .get_json ().get ('game_id'),
f'aceite com relógio negativo não derruba (HTTP {r .status_code })')
neg_id =r .get_json ().get ('game_id')if r .status_code ==200 else None 
with get_db ()as conn :
    row =conn .execute (
    "SELECT time_initial, white_time FROM games WHERE id = ?",
    (neg_id ,)).fetchone ()if neg_id else None 
    # Beta 121: negativo e corrompido, clamp p/ faixa minima (bandeira nao desliga).
check (row is not None and row ['time_initial']==10 and float (row ['white_time'])==10.0 ,
'revanche de relógio negativo nasce clampada a 10')

# --- C: pedidos cruzados — só um aceite vale (o 500 escondia isto) ---------
ce =register (client (),'RematchE81')
cf =register (client (),'RematchF81')
insert_game ('beta81-finished-c','RematchE81','RematchF81')
req_e =rematch_request (ce ,'beta81-finished-c')
req_f =rematch_request (cf ,'beta81-finished-c')
r1 =rematch_respond (cf ,req_e ,accept =True )
check (r1 .status_code ==200 and r1 .get_json ().get ('game_id'),
'primeiro aceite cruzado cria a revanche')
r2 =rematch_respond (ce ,req_f ,accept =True )
check (r2 .status_code ==409 ,
f'segundo aceite cruzado recusado com partida ativa (HTTP {r2 .status_code })')

# --- D: _safe_float não estoura com lixo numérico ---------------------------
check (game_mod ._safe_float (10 **400 ,7.5 )==7.5 ,
'_safe_float de inteiro gigante volta o padrão (sem OverflowError)')
check (game_mod ._safe_float (float ('inf'),7.5 )==7.5 
and game_mod ._safe_float (float ('nan'),7.5 )==7.5 
and game_mod ._safe_float ('abc',7.5 )==7.5 
and game_mod ._safe_float (None ,7.5 )==7.5 
and game_mod ._safe_float ('12.5',7.5 )==12.5 ,
'_safe_float saneia inf/NaN/texto/NULL e aceita número válido')

# --- E: /auth/me saneia contadores corrompidos ------------------------------
cg =register (client (),'MeCorrompido81',link_google =False )
with get_db ()as conn :
    conn .execute (
    "UPDATE users SET calibration_games = 'abc', "
    "display_name_changes = 'xyz' WHERE username = 'MeCorrompido81'")
r =cg .get ('/auth/me')
data =r .get_json ()or {}
check (r .status_code ==200 and data .get ('calibration_games')==0 
and data .get ('display_name_changes')==0 ,
'/auth/me devolve contadores saneados com texto corrompido')
with get_db ()as conn :
    conn .execute (
    "UPDATE users SET calibration_games = '7', "
    "display_name_changes = 3 WHERE username = 'MeCorrompido81'")
limiter ._requests .clear ()
r =cg .get ('/auth/me')
data =r .get_json ()or {}
check (data .get ('calibration_games')==7 and data .get ('display_name_changes')==3 ,
'/auth/me converte texto numérico para inteiro')

# --- F: estruturais ----------------------------------------------------------
game_py =read ('blueprints','game.py')
check ("last_move_time=time.time()"in game_py ,
'insert_game da revanche inclui time.time() como parâmetro (não comentário)')# Beta 166: helper unico
check ("_clamp_time_initial(rematch['time_initial'])"in game_py ,# Beta 121
'relógios da revanche clampados')
social_py =read ('blueprints','social.py')
check ('for _attempt in range(GIFT_INVENTORY_WRITE_ATTEMPTS):'in social_py 
and 'GIFT_INVENTORY_WRITE_ATTEMPTS = 10'in social_py ,# Beta 175: constante nomeada, mesmo valor
'aceite de presente tenta 10 escritas guardadas do inventário')
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v81')
check (f'?v={ASSET_V}'in read ('static','sw.js'),'precache do SW em beta81')
check (f'?v={ASSET_V}'in read ('templates','index.html','index.html'),f'assets ?v={ASSET_V}')

print ()
if errors :
    print (f"{len (errors )} FALHA(s):")
    for label in errors :
        print (' -',label )
    sys .exit (1 )
print ('Beta 81: todas as verificações passaram.')
