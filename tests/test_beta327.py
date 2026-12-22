"""Beta 327: latencia do poll /state — rating reusado da leitura do cabecalho.

Antes (Beta 326): o GET /game/<id>/state (poll de 800 ms) lia as
contas dos dois lados para nome/capa e o describe_ratings RE-lia o
rating do ator (+ do adversario no PvP online, + perfil/perfil do
adversario no Bermuda) em SELECTs separados: PvP online quente 6 SQL,
Bermuda 7, bot 4-5. Agora a SELECT de identidade ja traz
rating/calib2_games e os perfis Bermuda dos dois vem num IN unico;
a 1a chamada do describe_ratings reusa essas linhas (0/1 linha por
conta; gemeo volta ao legado) e as chamadas pos-liquidacao seguem
re-lendo frescas. Payload identico em todos os casos (sonda
probe327, 326 vs 327, 10 cenarios).
DATABASE_PATH=/tmp/b327.db python3 tests/test_beta327.py
"""
import os 
import sys 
import time 

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
sys .path .insert (0 ,ROOT )
sys .path .insert (0 ,os .path .join (ROOT ,'tests'))
os .environ .setdefault ('DATABASE_PATH','/tmp/b327.db')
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
from core .rating import describe_ratings ,RATING_PRE_NOT_READ # noqa: E402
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
PW ='Capy!327xyz'
FEN ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'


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
check ('avatar_hash, rating, calib2_games'in game_src ,
'SELECT de identidade do /state traz rating/calib2_games')
check ('pre_user=_pre_user, pre_opp_user=_pre_opp_user'in game_src ,
'chamada inicial do describe_ratings reusa as linhas')
check (game_src .count ('display_ratings = describe_ratings(')==3 ,
'3 chamadas ao describe_ratings no /state (1 com reuso + 2 pos-liquidacao)')
check (game_src .count ('pre_profile=_pre_profile')==1 ,
'reuso de perfil so na chamada inicial')
check ('RATING_PRE_NOT_READ'in read ('core','rating.py'),
'sentinela RATING_PRE_NOT_READ presente no rating.py')

# PG: as SELECTs novas sobrevivem a traducao de placeholders.
ID_SEL =("SELECT id, username, display_name, active_banner, active_frame, country_code, avatar_hash, rating, calib2_games "
"FROM users WHERE CAST(username AS TEXT) IN (?, ?)")
tr =translate_sql (ID_SEL )
check ('?'not in tr .sql and tr .sql .count ('%s')==2 ,'PG identidade: 2 placeholders ? -> %s')
PROF_SEL =("SELECT username, rating, calib2_games FROM classic_profiles "
"WHERE CAST(username AS TEXT) IN (?, ?) AND CAST(mode AS TEXT) = ?")
tr =translate_sql (PROF_SEL )
check ('?'not in tr .sql and tr .sql .count ('%s')==3 and 'IN'in tr .sql ,
'PG perfis: 3 placeholders ? -> %s, IN preservado')
HUM_SEL =("SELECT username, display_name, active_banner, active_frame, rating, calib2_games "
"FROM users WHERE CAST(username AS TEXT) = ?")
tr =translate_sql (HUM_SEL )
check ('?'not in tr .sql and tr .sql .count ('%s')==1 ,'PG humano(bot): 1 placeholder ? -> %s')

eu =client ('eu327t')
adv =client ('adv327t')
esp =client ('esp327t')
with get_db ()as conn :
    conn .execute ("UPDATE users SET rating=725, calib2_games=5 WHERE CAST(username AS TEXT)='eu327t'")
    conn .execute ("UPDATE users SET rating=900, calib2_games=0 WHERE CAST(username AS TEXT)='adv327t'")
    conn .execute ("INSERT OR REPLACE INTO classic_profiles (username, mode, rating, calib2_games)"
    " VALUES ('eu327t', 'blitz', 800, 5)")
    conn .execute ("INSERT OR REPLACE INTO classic_profiles (username, mode, rating, calib2_games)"
    " VALUES ('adv327t', 'blitz', 650, 1)")


def make_game (gid ,white ,black ,gtype ='pvp',classic ='',rated =1 ,bot_number =0 ,
bot_rating =0 ,classic_bot =0 ):
    with get_db ()as conn :
        conn .execute (
        "INSERT OR REPLACE INTO games (id, white_user, black_user, creator_user,"
        " creator_color, game_type, time_initial, time_increment, white_time,"
        " black_time, last_move_time, fen, history, turn, status, bot_number,"
        " bot_rating, classic_mode, classic_bot_number, rated)"
        " VALUES (?, ?, ?, ?, 'white', ?, 180, 2, 180, 180, ?, ?, '[]', 'w',"
        " 'active', ?, ?, ?, ?, ?)",
        (gid ,white ,black ,white ,gtype ,time .time (),FEN ,bot_number ,
        bot_rating ,classic ,classic_bot ,rated ))


make_game ('g327pvp','eu327t','adv327t')
make_game ('g327berm','eu327t','adv327t',classic ='blitz',rated =0 )
make_game ('g327bermnp','eu327t','adv327t',classic ='rapid',rated =0 )
make_game ('g327bot','eu327t','Bot: Teste327',gtype ='bot',rated =0 ,
bot_number =3 ,bot_rating =1200 )
make_game ('g327botberm','eu327t','Bot: Teste327',gtype ='bot',classic ='blitz',
rated =0 ,bot_rating =1500 ,classic_bot =2 )
make_game ('g327ghost','eu327t','fantasma327t')
make_game ('g327corrupt','eu327t','adv327t')


def state (cl ,gid ):
    return f'/game/{gid }/state?username=eu327t'


    # Aquecimento + base do espectador (describe vazio: sem SQL de rating).
get_counted (esp ,state (esp ,'g327pvp'))
r ,sql_spec ,_q =get_counted (esp ,state (esp ,'g327pvp'))
d =r .get_json (silent =True )or {}
check (r .status_code ==200 and d .get ('display_ratings')=={},
f'espectador: display_ratings vazio ({sql_spec } SQL)')

# --- PvP online: sem releituras de rating (antes +2 SQL vs espectador) ---
r ,sql ,queries =get_counted (eu ,state (eu ,'g327pvp'))
d =r .get_json (silent =True )or {}
# Ciclo 4 (c): mode da classe do ritmo (rating por classe, Ciclo 2).
check (d .get ('display_ratings')=={'kind':'online','mode':'blitz','my_rating':725 ,
'opp_rating':900 ,'calibrating':False ,'preview':{'win':15 ,'draw':5 ,'loss':-5 ,'calibrating':False }},
f'pvp online branco: ratings reusados {d .get ("display_ratings")}')
check (sql <=sql_spec ,
f'pvp online: {sql } SQL <= espectador {sql_spec } (sem SELECT de rating separado)')
check (not any ('SELECT rating, calib_base_rating'in q for q in queries )
and not any (q .startswith ('SELECT rating FROM users')for q in queries ),
'pvp online: nenhum SELECT de rating do describe no trace')

r ,sql ,_q =get_counted (adv ,'/game/g327pvp/state?username=adv327t')
d =r .get_json (silent =True )or {}
check (d .get ('display_ratings')=={'kind':'online','mode':'blitz','my_rating':900 ,
'opp_rating':725 ,'calibrating':True ,'preview':{'win':53 ,'draw':-47 ,'loss':-147 ,'calibrating':True }},
f'pvp online preto: ratings invertidos {d .get ("display_ratings")}')

# --- PvP Bermuda: perfis dos dois num IN unico (antes +3 SQL) ---
r ,sql ,queries =get_counted (eu ,state (eu ,'g327berm'))
d =r .get_json (silent =True )or {}
check (d .get ('display_ratings')=={'kind':'bermuda','mode':'blitz','my_rating':800 ,
'opp_rating':650 ,'calibrating':False ,'preview':{'win':6 ,'draw':-4 ,'loss':-14 ,'calibrating':False }},
f'pvp bermuda: perfis corretos {d .get ("display_ratings")}')
check (sql <=sql_spec +1 ,
f'pvp bermuda: {sql } SQL <= espectador+1 (IN de perfis) vs {sql_spec }')
check (sum ('FROM classic_profiles'in q for q in queries )==1 
and any ('FROM classic_profiles'in q and ' IN ('in q for q in queries ),
'pvp bermuda: 1 SELECT de perfis (IN), nenhum do legado')

r ,sql ,_q =get_counted (eu ,state (eu ,'g327bermnp'))
d =r .get_json (silent =True )or {}
check (d .get ('display_ratings')=={'kind':'bermuda','mode':'rapid','my_rating':None ,
'opp_rating':None ,'calibrating':True ,'preview':None },
f'pvp bermuda sem perfil: None/None {d .get ("display_ratings")}')

# --- Bot: leitura unica do humano com rating (antes +1/+2 SQL) ---
r ,sql ,queries =get_counted (eu ,state (eu ,'g327bot'))
d =r .get_json (silent =True )or {}
check (d .get ('display_ratings')=={'kind':'bot','mode':'','my_rating':725 ,
'opp_rating':1200 ,'calibrating':False ,
'calibration_step':0 ,'preview':None },
f'bot online: rating reusado {d .get ("display_ratings")}')
check (not any ('SELECT rating, calib_base_rating'in q for q in queries ),
'bot online: nenhum SELECT de rating separado no trace')

r ,sql ,queries =get_counted (eu ,state (eu ,'g327botberm'))
d =r .get_json (silent =True )or {}
check (d .get ('display_ratings')=={'kind':'bermuda','mode':'blitz','my_rating':800 ,
'opp_rating':1500 ,'calibrating':False ,'preview':{'win':18 ,'draw':8 ,'loss':-2 ,'calibrating':False }},
f'bot bermuda: perfil reusado {d .get ("display_ratings")}')

# --- Adversario sem conta e rating corrompido: payload do legado ---
r ,sql ,_q =get_counted (eu ,state (eu ,'g327ghost'))
d =r .get_json (silent =True )or {}
check ((d .get ('display_ratings')or {}).get ('opp_rating')is None 
and (d .get ('display_ratings')or {}).get ('my_rating')==725 ,
f'adversario fantasma: opp None {d .get ("display_ratings")}')

with get_db ()as conn :
    conn .execute ("UPDATE users SET rating='abc', calib2_games='xyz' WHERE CAST(username AS TEXT)='adv327t'")
    conn .execute ("UPDATE users SET rating='725' WHERE CAST(username AS TEXT)='eu327t'")
r ,sql ,_q =get_counted (eu ,state (eu ,'g327corrupt'))
d =r .get_json (silent =True )or {}
check ((d .get ('display_ratings')or {}).get ('opp_rating')==400 
and (d .get ('display_ratings')or {}).get ('my_rating')==725 ,
f'rating corrompido: fallback 400 {d .get ("display_ratings")}')
with get_db ()as conn :
    conn .execute ("UPDATE users SET rating=900, calib2_games=0 WHERE CAST(username AS TEXT)='adv327t'")
    conn .execute ("UPDATE users SET rating=725 WHERE CAST(username AS TEXT)='eu327t'")

    # --- Sem os parametros, o describe rele fresco (pos-liquidacao) ---
with get_db ()as conn :
    before =describe_ratings (conn ,'pvp','',0 ,0 ,'eu327t','adv327t','eu327t')
    conn .execute ("UPDATE users SET rating=730 WHERE CAST(username AS TEXT)='eu327t'")
    after =describe_ratings (conn ,'pvp','',0 ,0 ,'eu327t','adv327t','eu327t')
check (before .get ('my_rating')==725 and after .get ('my_rating')==730 ,
'describe sem pre le fresco (725 -> 730 apos UPDATE)')
check (RATING_PRE_NOT_READ is not None ,'sentinela exportada pelo rating.py')
with get_db ()as conn :
    conn .execute ("UPDATE users SET rating=725 WHERE CAST(username AS TEXT)='eu327t'")

    # --- Gemeo BLOB de perfil Bermuda: se o banco aceitar, cai no legado ---
_twin =False 
try :
    with get_db ()as conn :
        conn .execute ("INSERT INTO classic_profiles (username, mode, rating, calib2_games)"
        " VALUES (?, 'blitz', 1111, 0)",(b'eu327t',))
    _twin =True 
except Exception :# noqa: BLE001 - PK pode recusar; gate segue no codigo
    _twin =False 
if _twin :
    with get_db ()as conn :
        legacy =describe_ratings (conn ,'pvp','blitz',0 ,0 ,'eu327t','adv327t','eu327t')
    r ,sql ,queries =get_counted (eu ,state (eu ,'g327berm'))
    d =r .get_json (silent =True )or {}
    check (d .get ('display_ratings')==legacy ,
    f'gemeo BLOB de perfil: payload igual ao legado {d .get ("display_ratings")} vs {legacy }')
    check (any ('FROM classic_profiles WHERE CAST(username AS TEXT) = 'in q and ' IN ('not in q 
    for q in queries ),
    'gemeo BLOB de perfil: SELECT legado do perfil no trace (gate ativo)')
    with get_db ()as conn :
        conn .execute ("DELETE FROM classic_profiles WHERE CAST(username AS TEXT) = ? AND rating = 1111",
        ('eu327t',))
else :
    check ('<= 1'in game_src ,'gemeo de perfil recusado pelo PK: gate 0/1 conferido no codigo')

print ()
if errors :
    print (f'test_beta327 FALHOU: {len (errors )} checks')
    sys .exit (1 )
print ('test_beta327 PASS')
