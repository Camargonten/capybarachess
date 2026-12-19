"""Beta 63: dica (/bot_move) como oráculo do motor; desistência automática
da fila ranqueada sem guarda de last_move_time.

Bugs reproduzidos antes da correção:

1. ``/bot_move`` aceitava qualquer FEN do corpo da requisição: qualquer
   conta logada obtinha o lance do motor (rating até 3000) para posição
   arbitrária — inclusive copiada de uma partida ranqueada em andamento —
   sem a posição pertencer a nenhuma partida de treino dela. Correção: a
   dica exige o ``game_id`` da própria partida de treino contra bot
   (não ranqueada, não clássica/Bermuda, ativa, na vez do dono) e o lance
   é calculado a partir do FEN gravado no servidor; o FEN do cliente é
   ignorado.
2. A desistência automática do ``ranked_queue_join`` (quem entra na fila
   abandona a partida PvP anterior) liquidava com UPDATE guardado só por
   ``status = 'active'``. No PostgreSQL, um lance do adversário gravado
   entre a leitura das partidas ativas e o UPDATE (a trava global do join
   não bloqueia a trava por partida do /move) deixava a posição lida
   velha: a regra do mate impossível era avaliada na posição errada e o
   rating liquidava com o resultado errado. Correção: guarda
   ``COALESCE(last_move_time, -1) = COALESCE(?, -1)``, como nos demais
   fins desde a Beta 57; sem casar, nada liquida neste caminho.
3. O ``/game/restore`` calculava o lance pendente do bot e inseria a
   partida como ``active`` sem conferir de novo o fim do jogo: se esse
   lance dava mate (ex.: fool's mate f3/e5/g4/Qh4), a restaurada nascia
   travada numa posição terminal, sem lance legal — mesma classe do bug
   da Beta 53. Correção: depois do lance do bot, ``is_game_over`` recusa
   o restore com 400, como na conferência inicial.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta63.db python3 tests/test_beta63_audit.py
"""
import os 
import sys 
import time 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
from _csrf_client import install as _install_csrf_client # noqa: E402
from core .db import get_db # noqa: E402
from core .security import limiter # noqa: E402

BASE_DIR =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
app =_install_csrf_client (xadrez .app )
errors =[]
PASSWORD ='SenhaBeta63!'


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
    return c 


def insert_game (game_id ,white ,black ,game_type ='pvp',rated =0 ,turn ='w',fen =None ):
    with get_db ()as conn :
        conn .execute ("""
            INSERT INTO games (
                id, white_user, black_user, creator_user, creator_color, game_type,
                time_initial, time_increment, white_time, black_time, last_move_time,
                fen, history, turn, status, rated
            ) VALUES (?, ?, ?, ?, 'random', ?, 180, 2, 180, 180, ?,
                      ?, '[]', ?, 'active', ?)
        """,(game_id ,white ,black ,white ,game_type ,time .time (),
        fen or 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1',
        turn ,rated ))


def hint (c ,**body ):
    limiter ._requests .clear ()
    return c .post ('/bot_move',json =body )


    # --- A: contrato antigo (só FEN) não recebe mais lance do motor ----------
alice =register (client (),'DicaAlice63')
fen ='r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4'
r =hint (alice ,fen =fen ,rating =3000 )
check (r .status_code ==400 ,f'oráculo por FEN arbitrário recusado (veio {r .status_code })')

# --- B: dica na própria partida de treino continua funcionando -----------
r =alice .post ('/game/create',json ={
'mode':'bot','color':'white','time_control':'180,2',
'bot_number':1 ,'rated':False })
limiter ._requests .clear ()
check (r .status_code ==200 ,f'criar treino contra bot (veio {r .status_code })')
training_id =(r .get_json ()or {}).get ('game_id')
check (bool (training_id ),'treino tem game_id')
r =hint (alice ,game_id =training_id ,rating =3000 )
payload =r .get_json ()or {}
# Beta 290: sem Stockfish nesta maquina, dica 3000 e 503 honesto
# (nunca lance aleatorio disfarcado de 3000); com motor, 200+lance.
import shutil as _shutil 
_engine_ok =bool (_shutil .which ('stockfish'))
check ((r .status_code ==200 and isinstance (payload .get ('move'),str )
and 4 <=len (payload ['move'])<=5 )if _engine_ok 
else r .status_code in (200 ,503 ),
f'dica na própria vez devolve lance (veio {r .status_code } {payload })')

# --- C: dica na partida de outro jogador é recusada ----------------------
bob =register (client (),'DicaBob63')
r =hint (bob ,game_id =training_id ,rating =3000 )
check (r .status_code ==404 ,f'dica em partida alheia recusada (veio {r .status_code })')

# --- D: partida ranqueada contra bot não tem dica ------------------------
r =alice .post ('/game/create',json ={
'mode':'bot','color':'white','time_control':'180,2',
'bot_number':1 ,'rated':True })
limiter ._requests .clear ()
rated_id =(r .get_json ()or {}).get ('game_id')
r =hint (alice ,game_id =rated_id ,rating =3000 )
check (r .status_code ==400 ,f'dica em partida ranqueada recusada (veio {r .status_code })')

# --- E: partida PvP não tem dica -----------------------------------------
insert_game ('beta63-pvp','DicaAlice63','DicaBob63',game_type ='pvp',rated =1 )
r =hint (alice ,game_id ='beta63-pvp',rating =3000 )
check (r .status_code ==400 ,f'dica em partida PvP recusada (veio {r .status_code })')

# --- F: fora da vez do dono, sem dica ------------------------------------
insert_game ('beta63-noturn','BotQualquer63','DicaAlice63',game_type ='bot',rated =0 ,turn ='w')
r =hint (alice ,game_id ='beta63-noturn',rating =3000 )
check (r .status_code ==400 ,f'dica fora da vez recusada (veio {r .status_code })')

# --- G: guarda estrutural do handler e do cliente ------------------------
game_py =read ('blueprints','game.py')
handler =game_py [game_py .index ("def bot_move()"):]
check ("data.get('game_id')"in handler ,'handler exige game_id')
# Beta 104: o handler lê o FEN do servidor para game_fen (decodificado) e o
# usa na guarda pós-cálculo; chess.Board(game['fen']) virou chess.Board(game_fen).
check ("chess.Board(game_fen)"in handler ,'lance calculado do FEN do servidor')
check ("data.get('fen')"not in handler ,'handler não lê FEN do cliente')
html =read ('templates','index.html','index.html')
check ("game_id: currentGameId"in html ,'cliente manda game_id na dica')
check ("body: JSON.stringify({ fen: game.fen(), rating: 3000 })"not in html ,
'cliente não manda mais a posição local')

# --- H: sequência antiga da desistência automática x guarda nova ---------
# Reproduz na sequência de SQL: leitura da partida (last_move_time velho),
# lance do adversário gravado no meio, UPDATE antigo (só status) liquidando
# com a posição velha; UPDATE novo (com a guarda) não casa e nada liquida.
insert_game ('beta63-auto','DicaAlice63','DicaBob63',game_type ='pvp',rated =1 )
with get_db ()as conn :
    stale_lmt =conn .execute (
    "SELECT last_move_time FROM games WHERE id = 'beta63-auto'").fetchone ()[0 ]
    # O adversário joga no meio: last_move_time muda.
    conn .execute (
    "UPDATE games SET last_move_time = ? WHERE id = 'beta63-auto'",(stale_lmt +5 ,))
    old_style =conn .execute ("""
        UPDATE games SET status = 'resigned', winner = 'black'
        WHERE id = 'beta63-auto' AND status = 'active'
    """)
    check (old_style .rowcount ==1 ,
    'sequência antiga: UPDATE só por status liquidava mesmo com lance no meio')
    conn .execute ("UPDATE games SET status = 'active', winner = NULL WHERE id = 'beta63-auto'")
    new_style =conn .execute ("""
        UPDATE games SET status = 'resigned', winner = 'black'
        WHERE id = 'beta63-auto' AND status = 'active'
          AND COALESCE(last_move_time, -1) = COALESCE(?, -1)
    """,(stale_lmt ,))
    check (new_style .rowcount ==0 ,
    'guarda nova: lance no meio impede a liquidação com posição velha')

join_src =game_py [game_py .index ("def ranked_queue_join"):]
join_src =join_src [:join_src .index ("def ranked_queue_status")]
check ("COALESCE(last_move_time, -1) = COALESCE(?, -1)"in join_src ,
'ranked_queue_join usa a guarda de last_move_time na desistência automática')

# --- J: restore cujo lance pendente do bot dá mate é recusado ------------
# Mesma classe do bug da Beta 53 (resgate): a partida restaurada nascia
# 'active' numa posição terminal. Com o motor substituído pelo mate do
# fool's mate (f3, e5, g4, Qh4#), o restore deve responder 400 e não
# criar partida nenhuma.
import blueprints .game as game_module # noqa: E402

restore_user =register (client (),'Restore63')
original_bot_move =game_module .get_bot_move_fide 
game_module .get_bot_move_fide =lambda board ,rating ,remaining_time =None ,**kw :('d8h4',0 )
try :
    limiter ._requests .clear ()
    r =restore_user .post ('/game/restore',json ={
    'history':['f2f3','e7e5','g2g4'],'bot_number':1 ,
    'time_control':'180,2','color':'white',
    'white_time':180 ,'black_time':180 })
finally :
    game_module .get_bot_move_fide =original_bot_move 
check (r .status_code ==400 ,
f'restore com mate do bot no lance pendente recusado (veio {r .status_code })')
with get_db ()as conn :
    created =conn .execute (
    "SELECT COUNT(*) AS n FROM games WHERE white_user = ? OR black_user = ?",
    (restore_user_name :='Restore63',restore_user_name )).fetchone ()['n']
check (created ==0 ,'restore recusado não cria partida terminal')

# --- I: versão beta63 em config, SW e assets -----------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'?v={ASSET_V}'in read ('static','sw.js'),'precache do SW em beta64')
check (f'?v={ASSET_V}'in html ,f'assets ?v={ASSET_V}')

print ()
if errors :
    print (f'{len (errors )} FALHA(s):')
    for e in errors :
        print (' -',e )
    sys .exit (1 )
print ('Beta 63 OK')
