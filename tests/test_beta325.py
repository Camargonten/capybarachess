"""Beta 325: latencia do /ranking/online — meu rank fundido numa SELECT.

Antes (Beta 324): o GET /ranking/online (poll de 15 s), para usuario
logado fora do top 100, fazia a SELECT do ranking + um SELECT do
proprio id/rating + um COUNT de quantos estao a frente (3 statements
no endpoint). Agora id/rating/contagem vem numa SELECT so (contagem
como subconsulta escalar correlata, LIMIT 1): 1 SQL a menos no
caminho comum. Se o rating gravado for texto corrompido e o saneado
(_safe_int, Beta 86) divergir do CAST, cai no COUNT legado com o
valor saneado — payload identico em todos os casos (sonda probe325,
324 vs 325, 18 cenarios). DATABASE_PATH=/tmp/b325.db python3 tests/test_beta325.py
"""
import os 
import sys 

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
sys .path .insert (0 ,ROOT )
sys .path .insert (0 ,os .path .join (ROOT ,'tests'))
os .environ .setdefault ('DATABASE_PATH','/tmp/b325.db')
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
PW ='Capy!325xyz'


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
_stats ={'sql':0 }
_orig =dbmod .get_db_connection 


def _counting ():
    c =_orig ()
    try :
        c .set_trace_callback (lambda _s :_stats .__setitem__ ('sql',_stats ['sql']+1 ))
    except Exception :
        pass 
    return c 


def get_counted (cl ,path ):
    limiter ._requests .clear ()
    dbmod .get_db_connection =_counting 
    _stats ['sql']=0 
    try :
        r =cl .get (path )
    finally :
        dbmod .get_db_connection =_orig 
    return r ,_stats ['sql']


def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as fh :
        return fh .read ()


check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.330')

social_src =read ('blueprints','social.py')
FUSED =("SELECT id, rating, CAST(rating AS INTEGER) AS rating_cast, "
"(SELECT COUNT(*) FROM users u2 WHERE CAST(u2.rating AS INTEGER) > CAST(users.rating AS INTEGER) "
"OR (CAST(u2.rating AS INTEGER) = CAST(users.rating AS INTEGER) AND u2.id < users.id)) AS ahead "
"FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT) LIMIT 1")
# Ciclo 7: poll fundido numa SQL so (CTE eff materializada +
# top100 com total + linha meta com ahead contado na CTE).
check ("WITH eff AS MATERIALIZED ("in social_src
and "COUNT(*) OVER () AS total_players"in social_src
and "'meta'"in social_src and "AS rating_cast"in social_src ,
'SELECT fundida do poll presente (eff materializada + meta + ahead)')
check ("SELECT id, rating FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT)"not in social_src ,
'SELECT separado do meu rating removido')
check ('_saneado == mine['+"'rating_cast'"+']'in social_src ,
'gate saneado==CAST presente')
check (social_src .count ("SELECT COUNT(*) AS n FROM users u2 WHERE CAST({_eff.format(a='u2')} AS INTEGER) > ?")==1 ,
'COUNT legado mantido 1x (fallback, expressao _eff)')

tr =translate_sql (FUSED )
check ('?'not in tr .sql and tr .sql .count ('%s')==1 ,'PG: 1 placeholder ? -> %s, sem residuo')
check ('CAST(rating AS INTEGER)'in tr .sql and 'LIMIT 1'in tr .sql .upper (),
'PG: CAST/subconsulta/LIMIT 1 sobrevivem')

qa =client ('qa325a')# rank 1 (rating 9999)
qb =client ('qb325b')# rank 2 (rating 9000)
me =client ('qc325c')# o flutuante: rating mutado por cenario

# --- Ranking vazio: ninguem com rating ---
with get_db ()as conn :
    conn .execute ("UPDATE users SET rating = NULL")
r ,sql =get_counted (app .test_client (),'/ranking/online')
d =r .get_json (silent =True )or {}
check (r .status_code ==200 and d .get ('ranking')==[]and d .get ('total_players')==0 
and d .get ('current_user_rank')is None ,
f"vazio anonimo: ranking [] total 0 rank None ({r .status_code })")
r ,sql =get_counted (me ,'/ranking/online')
d =r .get_json (silent =True )or {}
check (r .status_code ==200 and d .get ('current_user_rank')is None and sql ==2 ,# Ciclo 7: poll fundido 3->2
f'vazio logado: rank None, 2 SQL ({sql })')

# --- 105 ranqueados sinteticos acima de todos (3000..2896) ---
with get_db ()as conn :
    conn .executemany (
    "INSERT INTO users (username, password, rating) VALUES (?, 'x', ?)",
    [(f'bot325_{i :03d}',3000 -i )for i in range (105 )])
    conn .execute ("UPDATE users SET rating = 9999 WHERE username = 'qa325a'")
    conn .execute ("UPDATE users SET rating = 9000 WHERE username = 'qb325b'")


def set_rating (value ):
    with get_db ()as conn :
        if value is None :
            conn .execute ("UPDATE users SET rating = NULL WHERE username = 'qc325c'")
        else :
            conn .execute ("UPDATE users SET rating = ? WHERE username = 'qc325c'",(value ,))


set_rating (400 )
r ,sql =get_counted (app .test_client (),'/ranking/online')
d =r .get_json (silent =True )or {}
check (r .status_code ==200 and d .get ('total_players')==108 and sql ==1 
and d .get ('current_user_rank')is None ,
f'anonimo quente: 1 SQL, total 108 ({sql })')

r ,sql =get_counted (qa ,'/ranking/online')
d =r .get_json (silent =True )or {}
check (d .get ('current_user_rank')==1 and sql ==2 ,
f'logado rank 1: rank 1, 2 SQL ({d .get ("current_user_rank")}, {sql })')

r ,sql =get_counted (qb ,'/ranking/online')
d =r .get_json (silent =True )or {}
check (d .get ('current_user_rank')==2 and sql ==2 ,
f'logado rank 2: rank 2, 2 SQL ({d .get ("current_user_rank")}, {sql })')

r ,sql =get_counted (me ,'/ranking/online')
d =r .get_json (silent =True )or {}
check (d .get ('current_user_rank')==108 and sql ==2 ,# Ciclo 7: poll fundido 3->2
f'fora do top 100 (400): rank 108, 2 SQL fundido ({d .get ("current_user_rank")}, {sql })')

r ,sql =get_counted (me ,'/ranking/online?mode=rapid')
d =r .get_json (silent =True )or {}
check (d .get ('current_user_rank')==108 and sql ==2 ,# Ciclo 7: poll fundido 3->2
f'fora do top 100 rapid: rank 108, 2 SQL ({d .get ("current_user_rank")}, {sql })')

set_rating (None )
r ,sql =get_counted (me ,'/ranking/online')
d =r .get_json (silent =True )or {}
check (d .get ('current_user_rank')is None and d .get ('total_players')==107 and sql ==2 ,# Ciclo 7: poll fundido 3->2
f'rating NULL: rank None, total 107, 2 SQL ({d .get ("current_user_rank")}, {d .get ("total_players")}, {sql })')

set_rating ('zzz')
r ,sql =get_counted (me ,'/ranking/online')
d =r .get_json (silent =True )or {}
check (d .get ('current_user_rank')==108 and sql ==3 ,# Ciclo 7: fallback 4->3
f"rating 'zzz' (fallback): rank 108 pelo saneado 400, 3 SQL ({d .get ('current_user_rank')}, {sql })")

set_rating ('1_000')
r ,sql =get_counted (me ,'/ranking/online')
d =r .get_json (silent =True )or {}
check (d .get ('current_user_rank')==108 and sql ==3 ,# Ciclo 7: fallback 4->3
f"rating '1_000' (fallback): rank 108, 3 SQL ({d .get ('current_user_rank')}, {sql })")

set_rating ('725')
r ,sql =get_counted (me ,'/ranking/online')
d =r .get_json (silent =True )or {}
check (d .get ('current_user_rank')==108 and sql ==2 ,# Ciclo 7: poll fundido 3->2
f"rating texto '725': rank 108, 2 SQL fundido ({d .get ('current_user_rank')}, {sql })")

set_rating ('9999999999999999999999')
r ,sql =get_counted (me ,'/ranking/online')
d =r .get_json (silent =True )or {}
check (d .get ('current_user_rank')==1 and sql ==2 ,
f'rating gigante: CAST satura e cai no topo, rank 1, 2 SQL ({d .get ("current_user_rank")}, {sql })')

print ()
if errors :
    print (f'test_beta325 FALHOU: {len (errors )} checks')
    sys .exit (1 )
print ('test_beta325 PASS')
