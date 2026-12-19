"""Beta 132 (revisao continua): jogo/analise/social/frontend.

500#108 primeiro lance limitado ao ritmo; #117 repeticao com contadores
divergentes; #139 record_result preserva o primeiro; #179 criador waiting
nao e espectador; #182 falha de motor sem lance aleatorio valendo selo/
Bermuda/rating; #186 takeback pelo campo turn; #194 empate calculado uma
vez; #241 busca numerica id exato primeiro; #365 UCI caixa alta/dict;
#378 mate 0; #403 migrate caminho com ?#%; #428/#429 allowlist/saneamento;
#433 fila sai com CSRF (keepalive); #444 premove repinta; #465 loadFriends
sem rejeicao solta. 300#240 previa da loja; #241 inventario normalizado;
#244 callbacks mortos; #253 intervalos com handle.

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta133.db python3 tests/test_beta133_audit.py
"""
import os ,sys ,json ,time ,sqlite3 ,tempfile ,urllib .parse 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .dirname (os .path .abspath (__file__ )))
ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
errors =[]
def check (c ,l ):
    print (('ok   'if c else 'FALHA'),l )
    if not c :errors .append (l )
def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as f :
        return f .read ()

tpl =read ('templates','index.html','index.html')
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'shell-{SW_V}'in read ('static','sw.js')and f'?v={ASSET_V}'in tpl ,'SW/assets beta133')
check ('body.beta-focus #connection-toast'in tpl ,'regra CSS do Gabriel preservada')
# Frontend estrutural
check ('navigator.sendBeacon'not in tpl and "keepalive: true"in tpl ,'fila sai com CSRF keepalive (500#433)')
check (tpl .count ('queuedPremoves = []')==2 and 'let queuedPremoves = [];'in tpl and 'clearPremoves(); // Beta 132'in tpl ,
'premove limpo repinta (500#444)')
check ('loadFriends();'not in tpl and tpl .count ('loadFriends().catch')>=3 ,
'loadFriends sem rejeicao solta (500#465)')
check ('PIECE_SKIN_FOLDERS'in tpl and 'safeColorHex'in tpl and 'Math.max(12, Math.min(64'in tpl ,
'allowlist skin/cor/badge (500#428/#429)')
check ('onDragStart'not in tpl and 'function onDrop'not in tpl and 'function onSnapEnd'not in tpl ,
'callbacks de arrasto mortos removidos (300#244)')
check ('gameChatPollInterval = setInterval'in tpl and 'takebackPollInterval = setInterval'in tpl 
and 'checkpointInterval = setInterval'in read ('static','capybara-studies.js'),
'intervalos com handle (300#253)')
check ('function normalizeInventory'in tpl and 'inventory = data.inventory'not in tpl ,
'inventario normalizado (300#241)')
check ("translateStaticPage('shop-preview-card')"in tpl and 'getBoundingClientRect().bottom < 0'in tpl ,
'previa da loja escopada (300#240)')
check ('!state.waiting_creator'in tpl ,'criador waiting nao e espectador no cliente (500#179)')

from blueprints .game import first_move_seconds_left ,_safe_board 
START ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
left10 =first_move_seconds_left ([],'w',time .time ()-1 ,'active',START ,time_initial =10 )
left180 =first_move_seconds_left ([],'w',time .time ()-1 ,'active',START ,time_initial =180 )
check (8.5 <left10 <=9.0 and 18.5 <left180 <=19.0 ,
f'primeiro lance limitado ao ritmo ({left10 :.1f}/{left180 :.1f}) (500#108)')

moves =['g1f3','g8f6','f3g1','f6g8','g1f3','g8f6','f3g1','f6g8']
hist =[{'uci':u ,'turn':'w'if i %2 ==0 else 'b'}for i ,u in enumerate (moves )]
board =_safe_board (START .replace (' - 0 1',' - 7 42'),hist )
check (board is not None and board .fen ().endswith (' - 7 42')and board .is_repetition (3 ),'repeticao preservada com contadores divergentes (500#117)')
bad =_safe_board ('rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1',hist )
check (bad is not None and not bad .is_repetition (3 ),'divergencia material segue pelo FEN (500#117)')

from core .analysis import expected_white ,analyze_game 
check (expected_white (10000 ,0 )==100.0 and expected_white (-10000 ,0 )==0.0 
and expected_white (0 ,0 )==50.0 ,'mate 0 terminal (500#378)')
try :
    analyze_game (['E2E4',{'uci':'e7e5'},{'uci':'G1F3'}],engine_factory =lambda :(_ for _ in ()).throw (RuntimeError ('sem motor')))
    _ok365 =True 
except ValueError :
    _ok365 =False 
except Exception :
    _ok365 =True # passou da validacao; motor falso pode falhar depois
check (_ok365 ,'analyze_game aceita caixa alta/dict (500#365)')
try :
    analyze_game ([{'sem':'uci'}]);_bad365 =False 
except ValueError :
    _bad365 =True 
check (_bad365 ,'analyze_game recusa dict sem uci (500#365)')

# 500#403 caminho com caracteres de URI
with tempfile .TemporaryDirectory ()as td :
    path =os .path .join (td ,'banco ?#%.db')
    c0 =sqlite3 .connect (path );c0 .execute ('CREATE TABLE t (x)');c0 .execute ('INSERT INTO t VALUES (7)');c0 .commit ();c0 .close ()
    src =sqlite3 .connect ('file:'+urllib .parse .quote (path )+'?mode=ro',uri =True )
    check (src .execute ('SELECT x FROM t').fetchone ()[0 ]==7 ,'migrate abre caminho ?#% (500#403)')
    src .close ()
check ('urllib.parse.quote(source_path)'in read ('tools','migrate_sqlite_to_postgres.py'),
'migrate usa quote (500#403)')

import xadrez 
from core .db import get_db 
from core .security import limiter 
from core .rating import record_result 
from _csrf_client import install as _install 
app =_install (xadrez .app )
PW ='senha-teste-132'
def reg (name ,rating =400 ):
    c =app .test_client ()
    c .post ('/register',json ={'username':name ,'password':PW })
    with get_db ()as conn :
        conn .execute ("UPDATE users SET google_sub=?, google_email=?, calibrated=1, rating=? WHERE username=?",
        (f'sub-{name }',f'{name }@example.com',rating ,name ))
    return c 

ana ,bia =reg ('Ana132'),reg ('Bia132')
# 500#139 primeiro registro vence (inclusive gemea BLOB)
with get_db ()as conn :
    record_result (conn ,'g132','Ana132','online','',400 ,500 ,'calib2',1 ,10 )
    record_result (conn ,'g132','Ana132','online','',500 ,300 ,'fide',0 ,0 )
    row =conn .execute ("SELECT old_rating, new_rating, delta FROM game_rating_results WHERE game_id='g132'").fetchone ()
    n =conn .execute ("SELECT COUNT(*) AS n FROM game_rating_results WHERE CAST(game_id AS TEXT)='g132'").fetchone ()['n']
check (tuple (row )==(400 ,500 ,100 )and n ==1 ,f'record_result preserva o primeiro ({tuple (row )}/{n }) (500#139)')

# 500#179 desafio cor aleatoria: criador waiting, nao espectador
limiter ._requests .clear ()
g =ana .post ('/game/create',json ={'mode':'pvp','color':'random','time_control':'180,2','rated':False }).get_json ()
gid =g ['game_id']
join =ana .post (f'/game/{gid }/join',json ={}).get_json ()
state =ana .get (f'/game/{gid }/state').get_json ()
check (join .get ('waiting_creator')is True and state .get ('waiting_creator')is True 
and state .get ('status')=='waiting',f'waiting_creator join/state ({join .get ("waiting_creator")}/{state .get ("waiting_creator")}) (500#179)')

# 500#241 busca numerica: id exato antes de display_name igual
with get_db ()as conn :
    me =conn .execute ("SELECT id FROM users WHERE username='Ana132'").fetchone ()['id']
    query132 =f'{me :02d}'
    conn .execute ("UPDATE users SET display_name=? WHERE username='Bia132'",(query132 ,))
found =bia .get (f'/users/search?query={query132 }').get_json ().get ('users',[])
check (found and found [0 ]['user_id']==me ,f'busca numerica id exato primeiro ({[u ["user_id"]for u in found ]}) (500#241)')

# 500#186 takeback com historico comecando de pretas
limiter ._requests .clear ()
with get_db ()as conn :
    conn .execute (
    "INSERT INTO games (id, creator_user, white_user, black_user, fen, history, status, turn, game_type, rated, time_initial, time_increment, white_time, black_time, last_move_time, takeback_requested_by) "
    "VALUES ('g132tb','Ana132','Ana132','Bia132',?,?,'active','w','pvp',0,180,2,180,180,?, 'Bia132')",
    ('rnbqkbnr/pppp1ppp/8/4p3/3P4/8/PPP1PPPP/RNBQKBNR b KQkq - 0 2',
    json .dumps ([{'uci':'e7e5','turn':'b'},{'uci':'d2d4','turn':'w'}]),time .time ()))
r =ana .post ('/game/g132tb/takeback',json ={'action':'accept'})
data =r .get_json ()or {}
check (r .status_code ==200 and data .get ('history')==[],
f'takeback pelo turn trunca certo ({r .status_code }/{data .get ("history")}) (500#186)')

# 500#182 falha de motor: selo/Bermuda/rating nao cria com lance aleatorio
import blueprints .game as game_mod 
orig =game_mod ._bot_move_strict 
game_mod ._bot_move_strict =lambda *a ,**k :(_ for _ in ()).throw (RuntimeError ('motor caiu'))
try :
    limiter ._requests .clear ()
    before =None 
    with get_db ()as conn :
        before =conn .execute ("SELECT COUNT(*) AS n FROM games").fetchone ()['n']
    r =ana .post ('/game/create',json ={'mode':'bot','color':'black','bot_number':1 ,'time_control':'180,2'})
    with get_db ()as conn :
        after =conn .execute ("SELECT COUNT(*) AS n FROM games").fetchone ()['n']
    check (r .status_code ==503 and after ==before ,
    f'falha de motor com selo = 503 sem partida ({r .status_code }/{before }->{after }) (500#182)')
finally :
    game_mod ._bot_move_strict =orig 

print ('FALHAS:',errors )if errors else print ('beta133 ok')
sys .exit (1 if errors else 0 )
