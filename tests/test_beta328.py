"""Beta 328: latencia do GET /friends — amigos + pendentes fundidos.

Antes (Beta 327): a lista de amigos e os pedidos recebidos eram 2
SELECTs sequenciais na mesma conexao (3 SQL por chamada com a sessao,
4 com o opt-in de avatar_hashes). Agora os dois ramos vem numa SELECT
so com UNION ALL (padrao das Betas 310/311): cada ramo mantem o
proprio ORDER BY/LIMIT dentro da subconsulta e o ROW_NUMBER() OVER
grava a posicao nas mesmas chaves de ordenacao; o ORDER BY externo
(kind, seq) devolve as duas listas na ordem original. Payload
identico em todos os casos (sonda probe328, 327 vs 328, 4 cenarios).
DATABASE_PATH=/tmp/b328.db python3 tests/test_beta328.py
"""
import os 
import sys 

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
sys .path .insert (0 ,ROOT )
sys .path .insert (0 ,os .path .join (ROOT ,'tests'))
os .environ .setdefault ('DATABASE_PATH','/tmp/b328.db')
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
PW ='Capy!328xyz'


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

social_src =read ('blueprints','social.py')
_f0 =social_src .index ("def list_friends():")
_f1 =social_src .index ("@social_bp.route('/friends/active_games'",_f0 )
friends_src =social_src [_f0 :_f1 ]
check ('Beta 328 (latencia)'in friends_src ,'comentario Beta 328 no list_friends')
check ('ROW_NUMBER() OVER (ORDER BY friend COLLATE NOCASE ASC)'in friends_src ,
'ROW_NUMBER do ramo de amigos presente')
check ('ROW_NUMBER() OVER (ORDER BY CAST(created_sort AS TEXT) DESC, sender_sort DESC)'in friends_src ,
'ROW_NUMBER do ramo de pendentes presente')
check ('SELECT fr.sender, u.display_name, u.active_banner FROM friend_requests fr JOIN users u'not in friends_src ,
'SELECT avulsa de pendentes removida do list_friends')
check (friends_src .count (') UNION ALL SELECT kind')==1 ,'1 UNION ALL de SQL no list_friends')

# PG: o formato fundido sobrevive a traducao (placeholders, COLLATE,
# ROW_NUMBER e julianday convertidos; nada cru vaza).
FUSED_SEL =("SELECT kind, seq, friend FROM ("
"SELECT 0 AS kind, ROW_NUMBER() OVER (ORDER BY friend COLLATE NOCASE ASC) AS seq, friend FROM ("
"SELECT friend FROM friend_requests fr WHERE CAST(fr.status AS TEXT) = 'accepted' "
"AND julianday(CAST(fr.created_at AS TEXT)) BETWEEN julianday('now', '-1 days') AND julianday('now', '+1 day') "
"AND CAST(fr.sender AS TEXT) = CAST(? AS TEXT) ORDER BY friend COLLATE NOCASE ASC LIMIT 500"
") UNION ALL SELECT kind, seq, friend FROM ("
"SELECT 1 AS kind, ROW_NUMBER() OVER (ORDER BY CAST(created_sort AS TEXT) DESC) AS seq, friend FROM ("
"SELECT CAST(fr.sender AS TEXT) AS friend, CAST(fr.created_at AS TEXT) AS created_sort "
"FROM friend_requests fr WHERE CAST(fr.recipient AS TEXT) = CAST(? AS TEXT) "
"ORDER BY CAST(fr.created_at AS TEXT) DESC LIMIT 50"
")) ORDER BY kind ASC, seq ASC")
tr =translate_sql (FUSED_SEL )
check ('?'not in tr .sql and tr .sql .count ('%s')==2 ,'PG fundida: 2 placeholders ? -> %s')
check ('COLLATE NOCASE'not in tr .sql and 'COLLATE'not in tr .sql ,'PG fundida: sem COLLATE cru')
check ('ROW_NUMBER'in tr .sql ,'PG fundida: ROW_NUMBER preservado')

me =client ('me328t')
for name in ('frienda328t','friendb328t','dupc328t','pendum328t',
'penddois328t','pendtres328t','velho328t','futuro328t'):
    client (name )
solo =client ('solo328t')
ME ='me328t'
with get_db ()as conn :
    conn .execute ("INSERT INTO friend_requests (sender, recipient, status, created_at) VALUES (?, ?, 'accepted', datetime('now', '-5 days'))",(ME ,'frienda328t'))
    conn .execute ("INSERT INTO friend_requests (sender, recipient, status, created_at) VALUES (?, ?, 'accepted', datetime('now', '-4 days'))",('friendb328t',ME ))
    conn .execute ("INSERT INTO friend_requests (sender, recipient, status, created_at) VALUES (?, ?, 'accepted', datetime('now', '-3 days'))",(ME ,'dupc328t'))
    conn .execute ("INSERT INTO friend_requests (sender, recipient, status, created_at) VALUES (?, ?, 'accepted', datetime('now', '-3 days'))",('dupc328t',ME ))
    conn .execute ("INSERT INTO friend_requests (sender, recipient, status, created_at) VALUES (?, ?, 'accepted', datetime('now', '-2 days'))",(ME ,'fantasma328t'))
    conn .execute ("INSERT INTO friend_requests (sender, recipient, status, created_at) VALUES (?, ?, 'pending', datetime('now', '-1 days'))",('pendum328t',ME ))
    conn .execute ("INSERT INTO friend_requests (sender, recipient, status, created_at) VALUES (?, ?, 'pending', datetime('now', '-2 days'))",('penddois328t',ME ))
    conn .execute ("INSERT INTO friend_requests (sender, recipient, status, created_at) VALUES (?, ?, 'pending', datetime('now', '-3 days'))",('pendtres328t',ME ))
    conn .execute ("INSERT INTO friend_requests (sender, recipient, status, created_at) VALUES (?, ?, 'pending', datetime('now', '-1 days'))",('sumido328t',ME ))
    conn .execute ("INSERT INTO friend_requests (sender, recipient, status, created_at) VALUES (?, ?, 'pending', datetime('now', '-40 days'))",('velho328t',ME ))
    conn .execute ("INSERT INTO friend_requests (sender, recipient, status, created_at) VALUES (?, ?, 'pending', datetime('now', '+2 days'))",('futuro328t',ME ))
    conn .execute ("UPDATE users SET avatar = ? WHERE username = ?",(b'\x89PNG\r\n\x1a\nfake-avatar-328','frienda328t'))
    conn .execute ("UPDATE users SET display_name = 'Amigo A', active_banner = 'capa-a328', active_frame = 'mold-a328' WHERE username = 'frienda328t'")
    conn .execute ("UPDATE users SET display_name = 'Pend Um', active_banner = 'capa-p1' WHERE username = 'pendum328t'")

r =me .get ('/friends')
check (r .status_code ==200 ,'GET /friends 200')
data =r .get_json ()
check (data .get ('friends')==['dupc328t','frienda328t','friendb328t'],
'amigos: ordem NOCASE, reciproco deduplicado, apagado fora')
check (data .get ('incoming')==['pendum328t','penddois328t','pendtres328t'],
'pendentes: DESC por created_at, apagado/velho/futuro fora')
det ={d ['username']:d for d in data .get ('friend_details',[])}
check (det .get ('frienda328t',{}).get ('display_name')=='Amigo A'
and det .get ('frienda328t',{}).get ('active_banner')=='capa-a328'
and det .get ('frienda328t',{}).get ('active_frame')=='mold-a328',
'detalhe do amigo A com nome/capa/moldura')
inc_det ={d ['username']:d for d in data .get ('incoming_details',[])}
check (inc_det .get ('pendum328t',{}).get ('display_name')=='Pend Um'
and inc_det .get ('pendum328t',{}).get ('active_banner')=='capa-p1',
'detalhe do pendente com nome/capa atuais')

# Quente: sessao (1) + SELECT fundida (1) = 2 SQL, sem a avulsa.
me .get ('/friends')# aquecimento
r ,sql_n ,queries =get_counted (me ,'/friends')
check (sql_n ==2 ,f'quente: 2 SQL (sessao + fundida), veio {sql_n }')
check (sum ('ROW_NUMBER'in q for q in queries )==1 ,'quente: 1 SELECT fundida com ROW_NUMBER')
check (not any ('SELECT fr.sender, u.display_name, u.active_banner FROM friend_requests fr JOIN users u'in q 
for q in queries ),'quente: sem SELECT avulsa de pendentes')

# Opt-in de avatar_hashes (Beta 306): mesmo payload de listas.
r2 =me .get ('/friends?avatar_hashes=frienda328t:0000000000000000')
check (r2 .status_code ==200 ,'opt-in avatar_hashes 200')
d2 =r2 .get_json ()
check (d2 .get ('friends')==data .get ('friends')and d2 .get ('incoming')==data .get ('incoming'),
'opt-in: mesmas listas de amigos/pendentes')

# Usuario vazio: listas vazias, 2 SQL.
r3 ,sql3 ,_q3 =get_counted (solo ,'/friends')
check (r3 .status_code ==200 and r3 .get_json ().get ('friends')==[]
and r3 .get_json ().get ('incoming')==[],'vazio: listas vazias')
check (sql3 ==2 ,f'vazio: 2 SQL, veio {sql3 }')

if errors :
    print (f'test_beta328 FALHOU: {len (errors )} checks')
    for e in errors :
        print (' -',e )
    sys .exit (1 )
print ('test_beta328 PASS')
