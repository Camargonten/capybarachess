"""Beta 330: latencia do GET /game/active — identidade do oponente na SELECT.

Antes (Beta 329): ao retomar a partida, o /game/active fazia 3 SQL
quentes — sessao + partidas ativas + player_identities dos
oponentes (mesma conexao desde a Beta 311, statement separado).
Agora nome/capa/moldura atuais do oponente vem como subconsultas
escalares com LIMIT 1 na propria SELECT de partidas (padrao das
Betas 322/329): 2 SQL por chamada, payload identico (sonda
probe330, 329 vs 330).
DATABASE_PATH=/tmp/b330.db python3 tests/test_beta330.py
"""
import os 
import sys 

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
sys .path .insert (0 ,ROOT )
sys .path .insert (0 ,os .path .join (ROOT ,'tests'))
os .environ .setdefault ('DATABASE_PATH','/tmp/b330.db')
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
PW ='Capy!330xyz'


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
_c0 =game_src .index ("def game_active():")
_c1 =game_src .index ("# Beta 138 (500#216): restore deriva",_c0 )
active_src =game_src [_c0 :_c1 ]
check ('Beta 330 (latencia)'in active_src ,'comentario Beta 330 no game_active')
check ("(SELECT display_name FROM users WHERE CAST(username AS TEXT) = CAST(CASE WHEN CAST(games.white_user AS TEXT) = ? THEN games.black_user ELSE games.white_user END AS TEXT) LIMIT 1) AS opp_name"in active_src ,
'subconsulta do nome do oponente presente')
check ("(SELECT active_banner FROM users WHERE CAST(username AS TEXT) = CAST(CASE WHEN CAST(games.white_user AS TEXT) = ? THEN games.black_user ELSE games.white_user END AS TEXT) LIMIT 1) AS opp_banner"in active_src ,
'subconsulta da capa do oponente presente')
check ("(SELECT active_frame FROM users WHERE CAST(username AS TEXT) = CAST(CASE WHEN CAST(games.white_user AS TEXT) = ? THEN games.black_user ELSE games.white_user END AS TEXT) LIMIT 1) AS opp_frame"in active_src ,
'subconsulta da moldura do oponente presente')
check ('_active_ids = player_identities'not in active_src ,'sem player_identities avulso no game_active')

# PG: a SELECT fundida sobrevive a traducao (5 placeholders ? -> %s,
# LIMIT 1 x3 preservados, nada cru vaza).
FUSED_SEL =("SELECT id, white_user, black_user, game_type, time_initial, time_increment, turn, fen, history, "
"(SELECT display_name FROM users WHERE CAST(username AS TEXT) = CAST(CASE WHEN CAST(games.white_user AS TEXT) = ? THEN games.black_user ELSE games.white_user END AS TEXT) LIMIT 1) AS opp_name, "
"(SELECT active_banner FROM users WHERE CAST(username AS TEXT) = CAST(CASE WHEN CAST(games.white_user AS TEXT) = ? THEN games.black_user ELSE games.white_user END AS TEXT) LIMIT 1) AS opp_banner, "
"(SELECT active_frame FROM users WHERE CAST(username AS TEXT) = CAST(CASE WHEN CAST(games.white_user AS TEXT) = ? THEN games.black_user ELSE games.white_user END AS TEXT) LIMIT 1) AS opp_frame "
"FROM games WHERE CAST(status AS TEXT) = 'active' AND (CAST(white_user AS TEXT) = ? OR CAST(black_user AS TEXT) = ?) "
"ORDER BY (CAST(updated_at AS TEXT) IS NULL) ASC, CAST(updated_at AS TEXT) DESC, "
"(CAST(created_at AS TEXT) IS NULL) ASC, CAST(created_at AS TEXT) DESC LIMIT 3")  # Ciclo 10: NULL por ultimo
tr =translate_sql (FUSED_SEL )
check ('?'not in tr .sql and tr .sql .count ('%s')==5 ,'PG fundida: 5 placeholders ? -> %s')
check (tr .sql .count ('LIMIT 1')==3 ,'PG fundida: LIMIT 1 x3 preservados')

me =client ('me330t')
client ('opp330a')
client ('opp330b')
client ('ghost330t')
client ('vazio330t')
ME ='me330t'


def ins_game (gid ,white ,black ,gtype ='pvp',upd ='2026-12-14 10:00:00'):
    with get_db ()as conn :
        conn .execute (
        "INSERT INTO games (id, white_user, black_user, creator_user, creator_color,"
        " game_type, time_initial, time_increment, white_time, black_time,"
        " last_move_time, status, rated, turn, fen, history, updated_at, created_at)"
        " VALUES (?, ?, ?, ?, 'random', ?, 180, 2, 180, 180,"
        " 0, 'active', 0, 'w', '', '', ?, ?)",
        (gid ,white ,black ,ME ,gtype ,upd ,upd ))


        # Eu de branco (oponente preto) e eu de preto (oponente branco).
ins_game ('g330a',ME ,'opp330a',upd ='2026-12-14 10:04:00')
ins_game ('g330b','opp330b',ME ,upd ='2026-12-14 10:03:00')
ins_game ('g330ghost',ME ,'ghost330t',upd ='2026-12-14 10:02:00')
ins_game ('g330bot',ME ,'Stockfish',gtype ='bot',upd ='2026-12-14 10:01:00')
ins_game ('g330old',ME ,'opp330a',upd ='2026-12-14 10:00:00')# fora do LIMIT 3
with get_db ()as conn :
    conn .execute ("UPDATE users SET display_name = 'Opp A330', active_banner = 'capa-a330', active_frame = 'mold-a330' WHERE username = 'opp330a'")
    conn .execute ("UPDATE users SET display_name = 'Opp B330', active_banner = '', active_frame = 'mold-b330' WHERE username = 'opp330b'")
    conn .execute ("UPDATE users SET display_name = '' WHERE username = 'ghost330t'")
    conn .execute ("DELETE FROM users WHERE username = 'ghost330t'")

r =me .get ('/game/active')
check (r .status_code ==200 ,'GET /game/active 200')
data =r .get_json ()
games =data .get ('games',[])
check ([g ['game_id']for g in games ]==['g330a','g330b','g330ghost'],
'ordem updated_at DESC + LIMIT 3 (bot e antiga fora)')
check (data .get ('game_id')=='g330a','game_id e o mais recente')
by_id ={g ['game_id']:g for g in games }
ga =by_id .get ('g330a',{})
check (ga .get ('opponent')=='opp330a'and ga .get ('opponent_display_name')=='Opp A330'
and ga .get ('opponent_banner')=='capa-a330'and ga .get ('opponent_frame')=='mold-a330'
and ga .get ('your_turn')is True ,
'eu de branco: nome/capa/moldura atuais do oponente preto, minha vez (turn w)')
gb =by_id .get ('g330b',{})
check (gb .get ('opponent')=='opp330b'and gb .get ('opponent_display_name')=='Opp B330'
and gb .get ('opponent_banner')==''and gb .get ('opponent_frame')=='mold-b330'
and gb .get ('your_turn')is False ,
'eu de preto: nome/capa/moldura atuais do oponente branco, vez dele')
gg =by_id .get ('g330ghost',{})
check (gg .get ('opponent')=='ghost330t'and gg .get ('opponent_display_name')=='ghost330t'
and gg .get ('opponent_banner')==''and gg .get ('opponent_frame')=='',
'oponente apagado: fallback p/ username, sem capa/moldura')

# Bot: sem linha em users, fallback p/ o proprio nome do bot.
with get_db ()as conn :
    conn .execute ("UPDATE games SET updated_at = '2026-12-14 11:00:00' WHERE id = 'g330bot'")
r =me .get ('/game/active')
top =(r .get_json ().get ('games')or [{}])[0 ]
check (top .get ('game_id')=='g330bot'and top .get ('opponent')=='Stockfish'
and top .get ('opponent_display_name')=='Stockfish'and top .get ('opponent_banner')=='',
'partida de bot no topo: fallback p/ Stockfish')

# Quente: sessao (1) + partidas fundida (1) = 2 SQL.
me .get ('/game/active')# aquecimento
r ,sql_n ,queries =get_counted (me ,'/game/active')
check (sql_n ==2 ,f'quente: 2 SQL, veio {sql_n }')
check (sum ('FROM games'in q for q in queries )==1 ,'quente: 1 SELECT de partidas')
check (not any (q .startswith ('SELECT username, display_name, active_banner, active_frame FROM users')
for q in queries ),'quente: sem SELECT avulsa de identidades')

# Sem partida ativa: lista vazia, mesmo formato de antes.
vazio =client ('vazio330t')
r =vazio .get ('/game/active')
check (r .status_code ==200 and r .get_json ()=={'game_id':None ,'games':[]},
'sem partida ativa: game_id None + games []')

# Anonimo 401.
anon =app .test_client ()
r =anon .get ('/game/active')
check (r .status_code ==401 ,'anonimo 401')

if errors :
    print (f'test_beta330 FALHOU: {len (errors )} checks')
    for e in errors :
        print (' -',e )
    sys .exit (1 )
print ('test_beta330 PASS')
