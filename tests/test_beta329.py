"""Beta 329: latencia do GET /game/<id>/chat — nome do remetente na SELECT.

Antes (Beta 328): o poll do chat (6 s em toda partida PvP) fazia 4 SQL
quentes — sessao + participante + mensagens + player_identities dos
remetentes. Agora o display_name do remetente vem como subconsulta
escalar com LIMIT 1 na propria SELECT de mensagens (padrao da Beta
322): 3 SQL por chamada, payload identico (sonda probe329, 328 vs 329;
a unica diferenca entre as sondas foi o created_at do relogio).
DATABASE_PATH=/tmp/b329.db python3 tests/test_beta330.py
"""
import os 
import sys 

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
sys .path .insert (0 ,ROOT )
sys .path .insert (0 ,os .path .join (ROOT ,'tests'))
os .environ .setdefault ('DATABASE_PATH','/tmp/b329.db')
if os .environ ['DATABASE_PATH'].startswith ('/tmp/'):
    for _suffix in ('','-wal','-shm'):
        try :
            os .unlink (os .environ ['DATABASE_PATH']+_suffix )
        except OSError :
            pass 
os .environ .setdefault ('APP_ENV','development')
os .environ .setdefault ('SECRET_KEY','local-test-secret')

import xadrez # noqa: E402
from _csrf_client import install as _install # noqa: E402
from core .db import get_db # noqa: E402
from core .db_postgres import translate_sql # noqa: E402
from core .security import limiter # noqa: E402
import core .db as dbmod # noqa: E402
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

app =_install (xadrez .app )
errors =[]
PW ='Capy!329xyz'


def check (cond ,label ):
    print (('ok   'if cond else 'FALHA'),label )
    if not cond :
        errors .append (label )


def client (name ):
    limiter ._requests .clear ()
    c =app .test_client ()
    r =c .post ('/register',json ={'username':name ,'password':PW })
    if r .status_code ==409 :# rerun no mesmo banco local
        r =c .post ('/login',json ={'username':name ,'password':PW })
    assert r .status_code ==200 ,(name ,r .status_code ,r .data [:120 ])
    return c 


_stats ={'sql':0 ,'queries':[]}
_orig =dbmod .get_db_connection 


def _counting ():
    c =_orig ()
    try :
        c .set_trace_callback (
        lambda s :(_stats .__setitem__ ('sql',_stats ['sql']+1 ),
        _stats ['queries'].append (s )))
    except Exception :
        pass 
    return c 


def get_counted (cl ,path ):
    limiter ._requests .clear ()
    dbmod .get_db_connection =_counting 
    _stats ['sql']=0 
    _stats ['queries']=[]
    try :
        r =cl .get (path )
    finally :
        dbmod .get_db_connection =_orig 
    return r ,_stats ['sql'],list (_stats ['queries'])


def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as fh :
        return fh .read ()


check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.330')

game_src =read ('blueprints','game.py')
_c0 =game_src .index ("def game_chat_list(game_id):")
_c1 =game_src .index ("@game_bp.route('/game/<game_id>/chat', methods=['POST'])",_c0 )
chat_src =game_src [_c0 :_c1 ]
check ('Beta 329 (latencia)'in chat_src ,'comentario Beta 329 no game_chat_list')
check ("(SELECT display_name FROM users WHERE CAST(username AS TEXT) = CAST(game_chat.sender AS TEXT) LIMIT 1) AS sender_name"in chat_src ,
'subconsulta escalar do remetente presente')
check ('_chat_ids = player_identities'not in chat_src ,'sem player_identities avulso no game_chat_list')

# PG: a SELECT fundida sobrevive a traducao (placeholders, CAST e
# LIMIT 1 preservados; nada cru vaza).
FUSED_SEL =("SELECT id, sender, message, created_at, "
"(SELECT display_name FROM users WHERE CAST(username AS TEXT) = CAST(game_chat.sender AS TEXT) LIMIT 1) AS sender_name "
"FROM game_chat WHERE CAST(game_id AS TEXT) = ? AND CAST(id AS INTEGER) > ? "
"AND NOT EXISTS (SELECT 1 FROM user_blocks WHERE CAST(blocker AS TEXT) = CAST(? AS TEXT) "
"AND CAST(blocked AS TEXT) = CAST(game_chat.sender AS TEXT)) "
"ORDER BY CAST(id AS INTEGER) ASC LIMIT 101")
tr =translate_sql (FUSED_SEL )
check ('?'not in tr .sql and tr .sql .count ('%s')==3 ,'PG fundida: 3 placeholders ? -> %s')
check ('LIMIT 1'in tr .sql ,'PG fundida: LIMIT 1 preservado')

me =client ('me329t')
opp =client ('opp329t')
client ('pal329t')
client ('sumido329t')
ME ='me329t'
with get_db ()as conn :
    conn .execute (
    "INSERT INTO games (id, white_user, black_user, creator_user, creator_color,"
    " game_type, time_initial, time_increment, white_time, black_time,"
    " last_move_time, status, rated, turn, fen, history)"
    " VALUES ('chat329t', ?, 'opp329t', ?, 'random', 'pvp', 180, 2, 180, 180,"
    " 0, 'active', 0, 'w', '', '')",(ME ,ME ))
    conn .execute (
    "INSERT INTO games (id, white_user, black_user, creator_user, creator_color,"
    " game_type, status) VALUES ('bot329t', ?, 'Stockfish', ?, 'random', 'bot', 'active')",
    (ME ,ME ))
    conn .execute ("INSERT INTO game_chat (game_id, sender, message) VALUES ('chat329t', ?, 'oi do me')",(ME ,))
    conn .execute ("INSERT INTO game_chat (game_id, sender, message) VALUES ('chat329t', 'opp329t', 'oi do opp')")
    conn .execute ("INSERT INTO game_chat (game_id, sender, message) VALUES ('chat329t', 'pal329t', 'oi do pal')")
    conn .execute ("INSERT INTO game_chat (game_id, sender, message) VALUES ('chat329t', 'sumido329t', 'oi do sumido')")
    conn .execute ("INSERT INTO user_blocks (blocker, blocked) VALUES (?, 'pal329t')",(ME ,))
    conn .execute ("UPDATE users SET display_name = 'Me Trez' WHERE username = ?",(ME ,))
    conn .execute ("UPDATE users SET display_name = 'Opp Trez' WHERE username = 'opp329t'")
    conn .execute ("UPDATE users SET display_name = '' WHERE username = 'sumido329t'")
    conn .execute ("DELETE FROM users WHERE username = 'sumido329t'")

r =me .get ('/game/chat329t/chat?after=0')
check (r .status_code ==200 ,'GET chat 200')
data =r .get_json ()
msgs =data .get ('messages',[])
check ([m ['message']for m in msgs ]==['oi do me','oi do opp','oi do sumido'],
'bloqueado fora, ordem por id preservada')
by_sender ={m ['sender']:m ['sender_display_name']for m in msgs }
check (by_sender .get (ME )=='Me Trez'and by_sender .get ('opp329t')=='Opp Trez',
'nomes atuais dos remetentes')
check (by_sender .get ('sumido329t')=='sumido329t',
'remetente apagado: fallback p/ username')
check (data .get ('has_more')is False and data .get ('next_after')==msgs [-1 ]['id'],
'has_more/next_after sem pagina cheia')

# Quente: sessao (1) + participante (1) + mensagens fundida (1) = 3 SQL.
me .get ('/game/chat329t/chat?after=0')# aquecimento
r ,sql_n ,queries =get_counted (me ,'/game/chat329t/chat?after=0')
check (sql_n ==3 ,f'quente: 3 SQL, veio {sql_n }')
check (sum ('FROM game_chat'in q for q in queries )==1 ,'quente: 1 SELECT de mensagens')
check (not any (q .startswith ('SELECT username, display_name, active_banner, active_frame FROM users')
for q in queries ),'quente: sem SELECT avulsa de identidades')

# Paginacao: 105 mensagens -> pagina de 100 com has_more, resto depois.
with get_db ()as conn :
    conn .executemany (
    "INSERT INTO game_chat (game_id, sender, message) VALUES ('chat329t', ?, ?)",
    [(ME ,f'extra {i }')for i in range (105 )])
r =me .get ('/game/chat329t/chat?after=0')
d =r .get_json ()
check (len (d .get ('messages',[]))==100 and d .get ('has_more')is True ,
'pagina cheia: 100 + has_more')
r =me .get (f"/game/chat329t/chat?after={d ['next_after']}")
d2 =r .get_json ()
check (len (d2 .get ('messages',[]))==8 and d2 .get ('has_more')is False ,
'resto: 8 sem has_more')

# Erros intactos: nao-participante 403, jogo inexistente 404, bot 400.
outsider =client ('fora329t')
r =outsider .get ('/game/chat329t/chat?after=0')
check (r .status_code ==403 ,'nao-participante 403')
r =me .get ('/game/naoexiste329t/chat?after=0')
check (r .status_code ==404 ,'jogo inexistente 404')
r =me .get ('/game/bot329t/chat?after=0')
check (r .status_code ==400 ,'jogo de bot 400')

# Anonimo 401.
anon =app .test_client ()
r =anon .get ('/game/chat329t/chat?after=0')
check (r .status_code ==401 ,'anonimo 401')

if errors :
    print (f'test_beta330 FALHOU: {len (errors )} checks')
    for e in errors :
        print (' -',e )
    sys .exit (1 )
print ('test_beta330 PASS')
