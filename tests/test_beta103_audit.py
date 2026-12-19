"""Beta 103 (revisão contínua 15 min): auditoria profunda.

Correções provadas aqui (todas reproduzidas antes da correção):
1. MELHORIAS_300 #7: FEN terminal (mate) com status 'active' nunca
   liquidava no poll /state (sem relógio a partida travava ativa).
   Agora liquida no poll, uma vez, com guarda por last_move_time.
2. MELHORIAS_300 #6: display_ratings calculado antes do
   resgate/timeout/terminal do mesmo poll — a resposta que encerrava
   mostrava o rating velho. Recalculado quando este poll liquida.
3. MELHORIAS_300 #8: timeout/resgate deixavam draw_offered_by e
   takeback_requested_by pendurados no payload e no banco. Limpos no
   UPDATE de todos os fins pelo poll e no payload se encerrada.
4. MELHORIAS_300 #21/#4 (fatia do /state): turn inválido ('x') pulava
   as duas guardas de timeout e ia cru ao payload; winner/reason das
   releituras `fresh` iam crus (BLOB derrubava o jsonify). Turno
   efetivo via _effective_turn e fresh decodificado.
5. MELHORIAS_300 #2: resign não liquidava a bandeira caída do
   adversário — desistir com ele estourado entregava a vitória a ele.
   _settle_expired_clock roda antes da desistência.

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta108.db python3 tests/test_beta108_audit.py
"""
import os ,sys ,time ,sqlite3 
sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .dirname (os .path .abspath (__file__ )))
import xadrez 
from _csrf_client import install as _install 
from core .db import get_db 
from core .security import limiter 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

app =_install (xadrez .app );errors =[];PASSWORD ='Capy!9876'
START ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
MATE ='rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3'
MATE_HIST =('[{"uci":"f2f3","san":"f3","turn":"w"},{"uci":"e7e5","san":"e5","turn":"b"},'
'{"uci":"g2g4","san":"g4","turn":"w"},{"uci":"d8h4","san":"Qh4#","turn":"b"}]')
def check (c ,l ):
    print (('ok   'if c else 'FALHA'),l )
    if not c :errors .append (l )
def read (*p ):
    return open (os .path .join (os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))),*p ),encoding ='utf-8').read ()
def reg (name ):
    limiter ._requests .clear ();c =app .test_client ()
    r =c .post ('/register',json ={'username':name ,'password':PASSWORD })
    assert r .status_code ==200 ,(r .status_code ,r .get_json ())
    limiter ._requests .clear ();return c 
def ins (gid ,**kw ):
    cols =dict (id =gid ,white_user ='alice103',black_user ='bob103',creator_user ='alice103',
    creator_color ='white',game_type ='pvp',time_initial =180 ,time_increment =2 ,
    white_time =180.0 ,black_time =180.0 ,last_move_time =time .time (),fen =START ,
    history ='[]',turn ='w',status ='active',bot_number =0 ,bot_rating =500 ,
    bot_seal ='',classic_mode ='',classic_bot_number =0 ,rated =1 ,
    created_at ='2026-12-01 10:00:00',updated_at ='2026-12-01 10:05:00')
    cols .update (kw )
    with get_db ()as conn :
        conn .execute (f"INSERT INTO games ({','.join (cols )}) VALUES ({','.join ('?'*len (cols ))})",tuple (cols .values ()))
def grow (gid ):
    with get_db ()as conn :
        r =conn .execute ("SELECT status, winner, draw_offered_by, takeback_requested_by FROM games WHERE id=?",(gid ,)).fetchone ()
    return (r ['status'],r ['winner'],r ['draw_offered_by'],r ['takeback_requested_by'])
alice =reg ('alice103');bob =reg ('bob103')

# --- 1) #7: FEN terminal ativa liquida no poll (sem relógio) ---
ins ('t103a',fen =MATE ,turn ='w',time_initial =0 ,time_increment =0 ,
white_time =0 ,black_time =0 ,last_move_time =None ,history =MATE_HIST )
r =alice .get ('/game/t103a/state?username=alice103');j =r .get_json ()or {}
check (r .status_code ==200 and j .get ('status')=='checkmate'and j .get ('winner')=='black',
f'#7 poll liquida mate ({r .status_code } {j .get ("status")}/{j .get ("winner")})')
check (grow ('t103a')[0 ]=='checkmate','#7 banco gravou checkmate')
r2 =bob .get ('/game/t103a/state?username=bob103')
check ((r2 .get_json ()or {}).get ('status')=='checkmate','#7 segundo poll estável (sem re-liquidar)')

# --- 2) #6: display_ratings da resposta do timeout = rating do banco ---
ins ('t103b',turn ='w',white_time =1.0 ,last_move_time =time .time ()-10 )
r =bob .get ('/game/t103b/state?username=bob103');j =r .get_json ()or {}
with get_db ()as conn :
    bob_rating_db =conn .execute ("SELECT rating FROM users WHERE username='bob103'").fetchone ()[0 ]
    alice_rating_db =conn .execute ("SELECT rating FROM users WHERE username='alice103'").fetchone ()[0 ]
check (j .get ('status')=='timeout'and (j .get ('display_ratings')or {}).get ('my_rating')==bob_rating_db ,
f'#6 display = banco ({(j .get ("display_ratings")or {}).get ("my_rating")} vs {bob_rating_db })')
check ((j .get ('display_ratings')or {}).get ('opp_rating')==alice_rating_db ,
f'#6 opp_rating = banco ({(j .get ("display_ratings")or {}).get ("opp_rating")} vs {alice_rating_db })')

# --- 3) #8: pendentes somem do payload e do banco no timeout do poll ---
ins ('t103c',turn ='w',white_time =1.0 ,last_move_time =time .time ()-10 ,
draw_offered_by ='alice103',takeback_requested_by ='bob103')
r =alice .get ('/game/t103c/state?username=alice103');j =r .get_json ()or {}
st ,wn ,dr ,tb =grow ('t103c')
check (j .get ('status')=='timeout'and j .get ('draw_offered_by')is None and j .get ('takeback_requested_by')is None ,
f'#8 payload limpo ({j .get ("draw_offered_by")}/{j .get ("takeback_requested_by")})')
check (dr is None and tb is None ,f'#8 banco limpo ({dr }/{tb })')

# --- 4) #21: turn inválido cai para a vez do FEN e o timeout liquida ---
ins ('t103d',turn ='x',white_time =1.0 ,last_move_time =time .time ()-10 )
r =alice .get ('/game/t103d/state?username=alice103');j =r .get_json ()or {}
check (j .get ('status')=='timeout'and j .get ('turn')=='w',
f'#21 turn=x liquida como brancas ({j .get ("status")}/{j .get ("turn")})')

# --- 5) #2: resign com adversário estourado vira derrota dele no relógio ---
# Beta 121: vez do FEN vence o campo turn; bandeira das pretas exige FEN b.
ins ('t103e',turn ='b',fen =START .replace (' w ',' b '),black_time =1.0 ,last_move_time =time .time ()-10 )
r =alice .post ('/game/t103e/resign',json ={'username':'alice103'});j =r .get_json ()or {}
check (r .status_code ==409 and j .get ('status')=='timeout'and j .get ('winner')=='white',
f'#2 resign vs bandeira = timeout branco ({r .status_code } {j .get ("status")}/{j .get ("winner")})')
check (grow ('t103e')[0 ]=='timeout','#2 banco timeout (não resigned)')

# --- 6) resign normal continua resign (sem bandeira) ---
ins ('t103f')
r =alice .post ('/game/t103f/resign',json ={'username':'alice103'});j =r .get_json ()or {}
check (r .status_code ==200 and j .get ('status')=='resigned'and j .get ('winner')=='black',
f'#2 resign normal intacto ({r .status_code } {j .get ("status")}/{j .get ("winner")})')
check (grow ('t103f')[2 ]is None and grow ('t103f')[3 ]is None ,'#8 resign limpa pendentes no banco')

# --- 7) estrutural: sem winner cru nas releituras do /state ---
gsrc =read ('blueprints','game.py')
state_src =gsrc [gsrc .index ("def game_state"):gsrc .index ("def game_move")]
check ("winner = fresh['winner']"not in state_src and "termination_reason = fresh['termination_reason']"not in state_src ,
'/state sem winner/reason crus nas releituras (#4)')
check ("_effective_turn(row)"in state_src ,'/state usa turno efetivo (#21)')

# --- 8) versão beta108 ---
check (f"APP_VERSION = '{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta108')
sw =read ('static','sw.js');tpl =read ('templates','index.html','index.html')
check (f'capybara-beta-shell-{SW_V}'in sw and f'?v={ASSET_V}'in sw ,'SW v103 + precache beta108')
check (f'?v={ASSET_V}'in tpl ,f'template ?v={ASSET_V}')

print ()
if errors :
    print (f'{len (errors )} FALHA(S)');sys .exit (1 )
print ('BETA103 OK')
