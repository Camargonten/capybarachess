"""Beta 76: bot pensando FORA da transação de escrita no /move.

Bug profundo de fluidez reproduzido antes da correção: o /move abria a
transação de escrita (BEGIN IMMEDIATE no SQLite; trava game:{id} no
PostgreSQL) e só então chamava o motor (até ~4 s de pensamento). Durante
o pensamento, outra conexão tentando escrever recebia "database is
locked" — o banco inteiro travava a cada lance de bot, atrasando
lances, desistências e logins concorrentes.

Correção: o lance do jogador é gravado e commitado (guarda de status +
last_move_time), o motor pensa sem transação aberta e o lance do bot é
reaplicado numa segunda transação curta que confere que a partida não
mudou no meio (histórico, vez, status e last_move_time). Se mudou
(resgate do /state, desistência, timeout, takeback), devolve o estado
verdadeiro sem aplicar o lance pensado nem liquidar de novo.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta76.db python3 tests/test_beta76_audit.py
"""
import json 
import os 
import sqlite3 
import sys 
import time 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
import blueprints .game as game_mod # noqa: E402
from core .config import DATABASE_PATH # noqa: E402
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
PASSWORD ='Senha@76test'


def check (condition ,label ):
    print (('ok   'if condition else 'FALHA'),label )
    if not condition :
        errors .append (label )


def read (*parts ):
    return open (os .path .join (BASE_DIR ,*parts ),encoding ='utf-8').read ()


def client ():
    limiter ._requests .clear ()
    return app .test_client ()


player =client ()
check (player .post ('/register',json ={'username':'alice76','password':PASSWORD }).status_code ==200 ,
'registra alice76')
orig_bot =game_mod ._bot_move_strict 


def fresh_bot_game (color ='white',time_control ='180,2'):
    with get_db ()as conn :
        conn .execute (
        "UPDATE games SET status = 'aborted', winner = 'aborted' "
        "WHERE status = 'active' AND (white_user = ? OR black_user = ?)",
        ('alice76','alice76'))
    limiter ._requests .clear ()
    made =player .post ('/game/create',json ={
    'mode':'bot','bot_number':1 ,'bot_rating':500 ,
    'time_control':time_control ,'color':color })
    return made .get_json ()['game_id']


def game_row (gid ):
    with get_db ()as conn :
        return conn .execute ("SELECT * FROM games WHERE id = ?",(gid ,)).fetchone ()


def first_legal (board ,bot_rating ,remaining_time =None ,**_lease ):# Beta 137: lease_game_id/lease_token
    return next (iter (board .legal_moves )).uci (),10 


    # --- 1) durante o pensamento, outra escrita NÃO trava ----------------------
gid =fresh_bot_game ()
probe ={}


def probing_bot (board ,bot_rating ,remaining_time =None ,**_lease ):# Beta 137: lease_game_id/lease_token
    start =time .time ()
    try :
        other =sqlite3 .connect (DATABASE_PATH ,timeout =0.5 )
        other .execute ("UPDATE games SET updated_at = updated_at WHERE id = ?",(gid ,))
        other .commit ()
        other .close ()
        probe ['result']='write-ok'
    except sqlite3 .OperationalError as exc :
        probe ['result']=f'locked: {exc }'
    probe ['elapsed']=time .time ()-start 
    time .sleep (0.4 )
    return next (iter (board .legal_moves )).uci (),400 


game_mod ._bot_move_strict =probing_bot 
try :
    limiter ._requests .clear ()
    resp =player .post (f'/game/{gid }/move',json ={'username':'alice76','move':'e2e4'})
finally :
    game_mod ._bot_move_strict =orig_bot 
data =resp .get_json ()
check (resp .status_code ==200 ,'lance aceito com bot pensando fora da transação')
check (probe .get ('result')=='write-ok'and probe .get ('elapsed',9 )<0.4 ,
f"escrita concorrente durante o pensamento não travou ({probe })")
check (bool (data .get ('bot_move')),'bot respondeu no mesmo /move')
row =game_row (gid )
hist =json .loads (row ['history'])
check (len (hist )==2 and hist [0 ]['uci']=='e2e4'and hist [1 ]['uci']==data ['bot_move']['uci'],
'histórico com lance do jogador + lance do bot, uma vez cada')
check (row ['status']=='active'and row ['turn']=='w','partida segue ativa na vez do jogador')
check (float (row ['white_time'])>0 and float (row ['black_time'])>0 ,'relógios saneados após o lance')

# --- 2) motor ocupado: 503 com lance do jogador já gravado -----------------
gid =fresh_bot_game ()


def busy_bot (board ,bot_rating ,remaining_time =None ,**_lease ):# Beta 137: lease_game_id/lease_token
    raise game_mod .EngineBusyError ('sem vaga')


game_mod ._bot_move_strict =busy_bot 
try :
    limiter ._requests .clear ()
    resp =player .post (f'/game/{gid }/move',json ={'username':'alice76','move':'d2d4'})
finally :
    game_mod ._bot_move_strict =orig_bot 
check (resp .status_code ==503 ,'motor ocupado responde 503')
row =game_row (gid )
hist =json .loads (row ['history'])
check (len (hist )==1 and hist [0 ]['uci']=='d2d4'and row ['turn']=='b'and row ['status']=='active',
'lance do jogador persistido aguardando o bot (resgate do /state joga depois)')

# --- 3) partida muda durante o pensamento: não aplica lance pensado -------
gid =fresh_bot_game ()


def ending_bot (board ,bot_rating ,remaining_time =None ,**_lease ):# Beta 137: lease_game_id/lease_token
# Simula o /state encerrando a partida (timeout) enquanto o bot pensa.
    other =sqlite3 .connect (DATABASE_PATH ,timeout =2 )
    other .execute ("UPDATE games SET status = 'timeout', winner = 'white', "
    "termination_reason = 'Tempo esgotado.' WHERE id = ?",(gid ,))
    other .commit ()
    other .close ()
    return next (iter (board .legal_moves )).uci (),400 


game_mod ._bot_move_strict =ending_bot 
try :
    limiter ._requests .clear ()
    resp =player .post (f'/game/{gid }/move',json ={'username':'alice76','move':'e2e4'})
finally :
    game_mod ._bot_move_strict =orig_bot 
data =resp .get_json ()
check (resp .status_code ==200 and data .get ('status')=='timeout'and data .get ('bot_move')is None ,
'mudança durante o pensamento devolve o estado verdadeiro, sem lance do bot')
row =game_row (gid )
hist =json .loads (row ['history'])
check (len (hist )==1 and row ['status']=='timeout',
'histórico não ganhou o lance pensado após o fim externo')

# --- 4) lance do bot que dá mate liquida uma única vez ---------------------
gid =fresh_bot_game ()
FOOLS_FEN ='rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq - 0 2'
FOOLS_HISTORY =json .dumps ([
{'uci':'f2f3','san':'f3','turn':'w'},
{'uci':'e7e5','san':'e5','turn':'b'},
{'uci':'g2g4','san':'g4','turn':'w'},
])
# Posição para o jogador (brancas) jogar g4 já aplicada no histórico acima
# está com vez das pretas; para o fluxo do /move, o jogador é o branco e a
# vez é dele ANTES do g4: refazemos com 2 meios-lances e vez das brancas.
PRE_FEN ='rnbqkbnr/pppp1ppp/8/4p3/8/5P2/PPPPP1PP/RNBQKBNR w KQkq - 0 2'
PRE_HISTORY =json .dumps ([
{'uci':'f2f3','san':'f3','turn':'w'},
{'uci':'e7e5','san':'e5','turn':'b'},
])
with get_db ()as conn :
    conn .execute ("UPDATE games SET fen = ?, history = ?, turn = 'w', last_move_time = ? WHERE id = ?",
    (PRE_FEN ,PRE_HISTORY ,time .time (),gid ))


def mating_bot (board ,bot_rating ,remaining_time =None ,**_lease ):# Beta 137: lease_game_id/lease_token
    return 'd8h4',400 


game_mod ._bot_move_strict =mating_bot 
try :
    limiter ._requests .clear ()
    resp =player .post (f'/game/{gid }/move',json ={'username':'alice76','move':'g2g4'})
finally :
    game_mod ._bot_move_strict =orig_bot 
data =resp .get_json ()
check (resp .status_code ==200 and data .get ('game_over')and data .get ('winner')=='black',
'mate do bot no lance pensado encerra a partida')
row =game_row (gid )
check (row ['status']!='active'and len (json .loads (row ['history']))==4 ,
'mate gravado uma única vez (4 meios-lances)')
with get_db ()as conn :
    awards =conn .execute ("SELECT COUNT(*) AS n FROM game_coin_awards WHERE game_id = ?",(gid ,)).fetchone ()['n']
check (awards <=1 ,f'moedas liquidadas no máximo uma vez (awards={awards })')

# --- 5) guarda estrutural: commit antes do pensamento no /move -------------
game_src =read ('blueprints','game.py')
move_start =game_src .index ("def game_move(game_id)")
move_end =game_src .index ("@game_bp.route('/game/<game_id>/resign'",move_start )
segment =game_src [move_start :move_end ]
commit_pos =segment .find ('conn.commit()')
think_pos =segment .find ('_bot_move_strict(board, bot_rating, remaining_time=bot_time')# Beta 137: + lease_game_id/lease_token
check (0 <commit_pos <think_pos ,
'código: commit do lance do jogador antes da chamada ao motor no /move')
check (segment .count ('begin_scoped_transaction(conn, f"game:{game_id}")')>=2 ,
'código: segunda transação curta para reaplicar o lance do bot')

# --- versão -----------------------------------------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')

print ()
if errors :
    print (f'{len (errors )} FALHA(s):')
    for err in errors :
        print (' -',err )
    sys .exit (1 )
print ('Beta 76: todos os checks passaram.')
