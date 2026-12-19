"""Beta 326: latencia da fila ranqueada — COUNT e status do jogo fundidos.

Antes (Beta 325): o GET /matchmaking/ranked/status (poll de ~2 s de
quem espera na fila) fazia, apos a SELECT da propria vaga, +1 SQL no
ramo waiting (COUNT de quem espera no mesmo ritmo) e +1 SQL no ramo
matched (SELECT do status do jogo pareado). Agora os dois vem como
subqueries na SELECT da vaga: 1 SQL a menos por poll nesses ramos.
O gate _cast_fiel so usa o valor fundido quando CAST(x AS TEXT) e
_as_text(x) coincidem por construcao (texto, NULL ou BLOB utf-8
valido); BLOB invalido e numeros rodam o SELECT/COUNT legado —
payload identico em todos os casos (sonda probe326, 325 vs 326,
12 cenarios). DATABASE_PATH=/tmp/b326.db python3 tests/test_beta326.py
"""
import os 
import sys 

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
sys .path .insert (0 ,ROOT )
sys .path .insert (0 ,os .path .join (ROOT ,'tests'))
os .environ .setdefault ('DATABASE_PATH','/tmp/b326.db')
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
PW ='Capy!326xyz'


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


    # Contagem de SQL por requisicao (mesmo truque da sonda): envolve as
    # conexoes novas com trace callback durante a chamada.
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
check ('AS waiting_same_tc'in game_src and 'AS game_status'in game_src ,
'subqueries fundidas presentes (waiting_same_tc + game_status)')
check ('def _cast_fiel(valor):'in game_src ,'gate _cast_fiel presente')
check (game_src .count ("SELECT COUNT(*) AS n FROM ranked_queue")==1 ,
'COUNT legado mantido 1x (fallback do gate)')
check (game_src .count ('SELECT status FROM games WHERE CAST(id AS TEXT) = ?')==1 ,
'SELECT legado do jogo mantido 1x (fallback do gate)')

FUSED =("SELECT status, game_id, time_control, allow_other_time_control, rating, min_rating, max_rating, "
"(SELECT rating FROM users WHERE CAST(username AS TEXT) = CAST(ranked_queue.username AS TEXT)) AS user_rating, "
"(SELECT 1 FROM users WHERE CAST(username AS TEXT) = CAST(ranked_queue.username AS TEXT)) AS user_exists, "
"(SELECT COUNT(*) FROM ranked_queue rq2 WHERE CAST(rq2.status AS TEXT) = 'waiting' AND CAST(rq2.time_control AS TEXT) = CASE WHEN ranked_queue.time_control IS NULL THEN '' ELSE CAST(ranked_queue.time_control AS TEXT) END) AS waiting_same_tc, "
"(SELECT status FROM games WHERE CAST(id AS TEXT) = CAST(ranked_queue.game_id AS TEXT)) AS game_status, "
"CAST((julianday('now') - julianday(queued_at)) * 86400 AS INTEGER) AS queued_seconds "
"FROM ranked_queue WHERE CAST(username AS TEXT) = ?")
tr =translate_sql (FUSED )
check ('?'not in tr .sql and tr .sql .count ('%s')==1 ,'PG: 1 placeholder ? -> %s, sem residuo')
check ('COUNT(*)'in tr .sql and 'CASE WHEN'in tr .sql and 'rq2'in tr .sql ,
'PG: COUNT/CASE/subquery rq2 sobrevivem a traducao')

me =client ('eu326t')
with get_db ()as conn :
    conn .execute ("INSERT OR IGNORE INTO games (id, creator_user, status) "
    "VALUES ('g326active', 'eu326t', 'active')")
    conn .execute ("INSERT OR IGNORE INTO games (id, creator_user, status) "
    "VALUES ('g326done', 'eu326t', 'finished')")


def queue_row (username ,tc ,status ='waiting',game_id =None ,rating =400 ,
mn =0 ,mx =800 ,allow =0 ):
    with get_db ()as conn :
        conn .execute (
        "INSERT OR REPLACE INTO ranked_queue "
        "(username, rating, min_rating, max_rating, time_control, status, "
        " game_id, queued_at, heartbeat_at, allow_other_time_control) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, ?)",
        (username ,rating ,mn ,mx ,tc ,status ,game_id ,allow ))


def clear_queue ():
    with get_db ()as conn :
        conn .execute ("DELETE FROM ranked_queue")


def my_row_count ():
    with get_db ()as conn :
        return conn .execute (
        "SELECT COUNT(*) AS n FROM ranked_queue "
        "WHERE CAST(username AS TEXT) = 'eu326t'").fetchone ()['n']


STATUS ='/matchmaking/ranked/status'

# Aquecimento: a 1a chamada paga varreduras de limpeza; as contagens
# relativas abaixo comparam polls ja quentes entre si.
clear_queue ()
r ,_sql_warm ,_q =get_counted (me ,STATUS )
check (r .status_code ==200 and (r .get_json (silent =True )or {}).get ('status')=='idle',
'aquecimento idle 200')

r ,sql_idle ,_q =get_counted (me ,STATUS )
d =r .get_json (silent =True )or {}
check (r .status_code ==200 and d .get ('status')=='idle',
f'idle quente: status idle ({sql_idle } SQL)')

r ,sql ,_q =get_counted (app .test_client (),STATUS )
check (r .status_code ==401 and sql ==0 ,
f'anonimo: 401, 0 SQL ({r .status_code }, {sql })')

# --- waiting sozinho: sem COUNT separado (o ramo ainda paga o
# rematch_waiting_player, que nao e tocado por esta rodada) ---
clear_queue ()
queue_row ('eu326t','180,2')
r ,sql ,queries =get_counted (me ,STATUS )
d =r .get_json (silent =True )or {}
check (d .get ('status')=='waiting'and d .get ('waiting_players')==1 
and d .get ('allow_other_time_control')is False and sql <=sql_idle +3 ,
f'waiting sozinho: waiting_players 1, {sql } SQL (idle {sql_idle } + rematch)')
check (not any (q .startswith ('SELECT COUNT(*) AS n FROM ranked_queue')for q in queries ),
'waiting: nenhum COUNT separado no trace')
check (sum ('waiting_same_tc'in q for q in queries )==1 ,
'waiting: subquery waiting_same_tc 1x na SELECT da vaga')

# --- waiting com outros do mesmo ritmo e de outro ritmo ---
clear_queue ()
queue_row ('eu326t','180,2')
queue_row ('outro1','180,2',rating =2000 ,mn =1900 ,mx =2100 )
queue_row ('outro2','180,2',rating =2100 ,mn =2000 ,mx =2200 )
queue_row ('outro3','300,3',rating =2000 ,mn =1900 ,mx =2100 )
r ,sql ,queries =get_counted (me ,STATUS )
d =r .get_json (silent =True )or {}
check (d .get ('waiting_players')==3 and sql <=sql_idle +3 
and not any (q .startswith ('SELECT COUNT(*) AS n FROM ranked_queue')for q in queries ),
f'waiting com outros: waiting_players 3 (so o mesmo ritmo), {sql } SQL, sem COUNT separado')

# --- tc BLOB utf-8 valido: fundido, conta o waiter texto ---
clear_queue ()
queue_row ('eu326t',b'180,2')
queue_row ('outro1','180,2',rating =2000 ,mn =1900 ,mx =2100 )
r ,sql ,queries =get_counted (me ,STATUS )
d =r .get_json (silent =True )or {}
check (d .get ('waiting_players')==2 and sql <=sql_idle +3 
and not any (q .startswith ('SELECT COUNT(*) AS n FROM ranked_queue')for q in queries ),
f'tc BLOB valido: waiting_players 2 fundido, {sql } SQL, sem COUNT separado')

# --- tc BLOB invalido: gate cai no COUNT legado (payload do legado) ---
clear_queue ()
queue_row ('eu326t',b'\xff\xfe')
queue_row ('outro1','��',rating =2000 ,mn =1900 ,mx =2100 )
queue_row ('outro2',b'\xff\xfe',rating =2100 ,mn =2000 ,mx =2200 )
r ,sql ,queries =get_counted (me ,STATUS )
d =r .get_json (silent =True )or {}
check (d .get ('waiting_players')==1 and sql <=sql_idle +3 ,
f'tc BLOB invalido: waiting_players 1 pelo legado, {sql } SQL (idle + rematch + COUNT)')
check (sum (q .startswith ('SELECT COUNT(*) AS n FROM ranked_queue')for q in queries )==1 ,
'tc BLOB invalido: COUNT legado 1x no trace')

# --- matched com jogo ativo: sem SELECT separado do jogo ---
clear_queue ()
queue_row ('eu326t','180,2',status ='matched',game_id ='g326active')
r ,sql ,queries =get_counted (me ,STATUS )
d =r .get_json (silent =True )or {}
check (d .get ('status')=='matched'and d .get ('game_id')=='g326active'
and sql ==sql_idle and my_row_count ()==1 ,
f'matched ativo: matched, {sql } SQL == idle, vaga mantida')
check (not any (q .startswith ('SELECT status FROM games')for q in queries ),
'matched: nenhum SELECT separado de games no trace')

# --- matched game_id BLOB valido ---
clear_queue ()
queue_row ('eu326t','180,2',status ='matched',game_id =b'g326active')
r ,sql ,_q =get_counted (me ,STATUS )
d =r .get_json (silent =True )or {}
check (d .get ('status')=='matched'and d .get ('game_id')=='g326active'and sql ==sql_idle ,
f'matched game_id BLOB valido: matched, {sql } SQL')

# --- matched jogo finalizado/inexistente: idle + vaga apagada (+DELETE) ---
clear_queue ()
queue_row ('eu326t','180,2',status ='matched',game_id ='g326done')
r ,sql ,_q =get_counted (me ,STATUS )
d =r .get_json (silent =True )or {}
check (d .get ('status')=='idle'and my_row_count ()==0 and sql ==sql_idle +1 ,
f'matched finalizado: idle, vaga apagada, {sql } SQL (idle+DELETE)')

clear_queue ()
queue_row ('eu326t','180,2',status ='matched',game_id ='naoexiste326')
r ,sql ,_q =get_counted (me ,STATUS )
d =r .get_json (silent =True )or {}
check (d .get ('status')=='idle'and my_row_count ()==0 and sql ==sql_idle +1 ,
f'matched inexistente: idle, vaga apagada, {sql } SQL (idle+DELETE)')

# --- allow_other e queued_seconds seguem no payload ---
clear_queue ()
queue_row ('eu326t','180,2',allow =1 )
r ,sql ,_q =get_counted (me ,STATUS )
d =r .get_json (silent =True )or {}
check (d .get ('allow_other_time_control')is True and d .get ('queued_seconds')==0 ,
'waiting allow_other=1: payload mantido')

print ()
if errors :
    print (f'test_beta326 FALHOU: {len (errors )} checks')
    sys .exit (1 )
print ('test_beta326 PASS')
