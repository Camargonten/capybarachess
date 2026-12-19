"""Beta 323: latencia em /clubs/list — "sou membro?" fundido via EXISTS.

Antes (Beta 322): GET /clubs/list logado fazia, apos a SELECT de
clubes, um SELECT separado de club_members p/ montar o conjunto de
clubes do usuario (usado no _hidden e no is_member de cada cartao).
Agora a coluna is_mine (EXISTS correlacionado com o mesmo predicado
CAST de username de antes) vem na SELECT principal — 1 SQL a menos
em toda chamada logada, mesma conexao/snapshot. Anonimo (sem
username) usa literal 0, sem placeholder. Medido local (sonda
probe323, 322 vs 323): quente 4 -> 3 SQL (recommended 5 -> 4),
payloads identicos campo a campo (membro, lider, nao-membro,
busca q, ranking, recommended, anonimo 401).
DATABASE_PATH=/tmp/b323.db PYTHONPATH=/tmp/capy-deps python3 tests/test_beta323.py
"""
import os 
import sys 

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
sys .path .insert (0 ,ROOT )
sys .path .insert (0 ,os .path .join (ROOT ,'tests'))
os .environ .setdefault ('DATABASE_PATH','/tmp/b323.db')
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
PW ='Capy!323xyz'


def check (cond ,label ):
    print (('ok   'if cond else 'FALHA'),label )
    if not cond :
        errors .append (label )


def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as fh :
        return fh .read ()


def client (name ):
    limiter ._requests .clear ()
    c =app .test_client ()
    r =c .post ('/register',json ={'username':name ,'password':PW })
    if r .status_code ==409 :
        r =c .post ('/login',json ={'username':name ,'password':PW })
    assert r .status_code ==200 ,(name ,r .status_code ,r .data [:120 ])
    return c 


    # contagem de SQL/conexoes (mesmo metodo das Betas 297-322)
_stats ={'sql':0 ,'queries':[],'conn':0 }
_orig_get_conn =dbmod .get_db_connection 


def _counting_conn ():
    _stats ['conn']+=1 
    conn =_orig_get_conn ()
    try :
        conn .set_trace_callback (
        lambda s :(_stats .__setitem__ ('sql',_stats ['sql']+1 ),
        _stats ['queries'].append (s )))
    except Exception :
        pass 
    return conn 


dbmod .get_db_connection =_counting_conn 


def counted (fn ):
    limiter ._requests .clear ()
    _stats ['sql']=0 
    _stats ['queries']=[]
    _stats ['conn']=0 
    result =fn ()
    return result ,_stats ['sql'],list (_stats ['queries']),_stats ['conn']


check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.323')

a =client ('club323a')# lider do clube publico
b =client ('club323b')# membro do publico; nao-membro do privado
c =client ('club323c')# lider do clube privado
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins = 5000, rating = 900")

r =a .post ('/clubs/create',json ={'name':'Clube Publico 323','description':'desc publica',
'privacy':'public','tag':'PUB','slogan':'vai capivara'})
check (r .status_code ==200 ,f'cria clube publico ({r .status_code })')
pub_id =r .get_json ()['club_id']
r =b .post ('/clubs/join',json ={'club_id':pub_id })
check (r .status_code ==200 ,f'b entra no publico ({r .status_code })')
r =c .post ('/clubs/create',json ={'name':'Clube Secreto 323','description':'desc secreta',
'privacy':'private_approval','tag':'SEC','slogan':'shh'})
check (r .status_code ==200 ,f'cria clube privado ({r .status_code })')
priv_id =r .get_json ()['club_id']

# quente: 3 SQL (era 4 na 322) e EXISTS 1x, sem SELECT separado de membros
r ,n_sql ,queries ,n_conn =counted (lambda :b .get ('/clubs/list'))
data =r .get_json ()
check (r .status_code ==200 and n_sql ==3 ,f'quente 3 SQL (veio {n_sql })')
check (sum ('EXISTS'in q .upper ()and 'CLUB_MEMBERS'in q .upper ()for q in queries )==1 ,
'EXISTS de membro 1x na quente')
check (not any (q .strip ().upper ().startswith ('SELECT CLUB_ID FROM CLUB_MEMBERS')for q in queries ),
'sem SELECT separado de clubes do usuario')
pub =next (x for x in data ['clubs']if x ['id']==pub_id )
priv =next (x for x in data ['clubs']if x ['id']==priv_id )
check (pub ['is_member']is True and pub ['description']=='desc publica','membro: publico completo')
check (priv ['is_member']is False and priv ['description']==''and priv ['leader']==''
and priv ['xp']==0 and priv ['tag']=='','nao-membro: privado oculto (cartao de visita)')

# lider ve o proprio privado completo e is_leader
r =c .get ('/clubs/list?q=secreto')
priv_c =r .get_json ()['clubs'][0 ]
check (priv_c ['is_member']is True and priv_c ['is_leader']is True 
and priv_c ['description']=='desc secreta','lider: privado completo + is_leader')

# variantes seguem com 1 SQL a menos e payloads certos
r ,n_sql ,_ ,_ =counted (lambda :b .get ('/clubs/list?sort=recommended'))
check (r .status_code ==200 and n_sql ==3 ,f'recommended 3 SQL (veio {n_sql }; era 4 na 323, 5 na 322)')
r =b .get ('/clubs/list?sort=ranking')
check (r .status_code ==200 and len (r .get_json ()['clubs'])==2 ,'ranking lista os 2 clubes')
r =b .get ('/clubs/list?q=secreto')
check (r .status_code ==200 and [x ['id']for x in r .get_json ()['clubs']]==[priv_id ],
'busca q acha o privado pelo nome')

# gemea BLOB do username em club_members: CAST AS TEXT mantem a membership
with get_db ()as conn :
    conn .execute ("INSERT INTO club_members (club_id, username, role) VALUES (?, CAST('club323b' AS BLOB), 'member')",
    (priv_id ,))
r =b .get ('/clubs/list?q=secreto')
check (r .get_json ()['clubs'][0 ]['is_member']is True ,'gemea BLOB de username: is_member True (CAST)')
with get_db ()as conn :
    conn .execute ("DELETE FROM club_members WHERE typeof(username) = 'blob'")

    # anonimo: 401 como antes (guarda global de auth)
r =app .test_client ().get ('/clubs/list')
check (r .status_code ==401 ,f'anonimo 401 ({r .status_code })')

# fonte: EXISTS fundido presente, leitura separada removida
src =read ('blueprints','social.py')
check ('EXISTS(SELECT 1 FROM club_members cm'in src ,'fonte: EXISTS fundido presente')
check ('SELECT club_id FROM club_members WHERE CAST(username AS TEXT) = CAST(? AS TEXT)", (username,)).fetchall()'not in src ,
'fonte: SELECT separado de clubes do usuario removido')

# traducao PostgreSQL da forma fundida (SELECT completa com 1 placeholder do EXISTS)
fused =("SELECT EXISTS(SELECT 1 FROM club_members cm WHERE CAST(cm.username AS TEXT) = CAST(? AS TEXT) "
"AND cm.club_id = clubs.id) AS is_mine, id FROM clubs WHERE LOWER(name) LIKE ? ESCAPE '\\'")
tr =translate_sql (fused )
check ('?'not in tr .sql and tr .sql .count ('%s')==2 ,'PG: 2 placeholders ? -> %s, sem residuo')
check ('EXISTS'in tr .sql .upper ()and 'CAST(cm.username AS TEXT)'in tr .sql ,'PG: EXISTS e CAST sobrevivem')

print ()
if errors :
    print (f'test_beta323 FALHOU: {len (errors )} checks')
    sys .exit (1 )
print ('test_beta323 PASS')
