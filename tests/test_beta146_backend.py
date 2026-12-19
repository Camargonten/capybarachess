"""Beta 146 (backend): livro anti-farm de XP de clube (500#328),
tabela de torneio sem resign de 1 lance/retroativo/sobreposto
(500#301) e editar/denunciar mensagem direta (500#258, parcial:
rotas prontas, botao na tela e outra frente).

Reproduzido antes: XP de entrada+diario 10 -> purga de reset/delete
apagava club_events -> repetir pagava de novo (20); resign de 1
lance pontuava nos dois torneios sobrepostos.
DATABASE_PATH=/tmp/b146back.db python3 tests/test_beta147_backend.py
"""
import datetime 
import json 
import os 
import sqlite3 
import sys 

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
sys .path .insert (0 ,ROOT )
sys .path .insert (0 ,os .path .join (ROOT ,'tests'))
errors =[]


def check (cond ,label ):
    print (('ok   'if cond else 'FALHA'),label )
    if not cond :
        errors .append (label )


def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as f :
        return f .read ()


# re-travado ciclo 3: import _versao antes do primeiro uso (NameError)
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
check (f"'{APP_VERSION}'"in read ('core','config.py'),
'APP_VERSION beta.204')

from _csrf_client import install # noqa: E402
from xadrez import create_app # noqa: E402

app =install (create_app ())
app .config ['TESTING']=True 
alice =app .test_client ()
bob =app .test_client ()
check (alice .post ('/register',json ={'username':'alice146',
'password':'senha-forte-146'}).status_code ==200 ,
'registro alice')
check (bob .post ('/register',json ={'username':'bob146',
'password':'senha-forte-146'}).status_code ==200 ,
'registro bob')
db =sqlite3 .connect (os .environ ['DATABASE_PATH'])
db .row_factory =sqlite3 .Row 


def ex (sql ,params =()):
    db .execute (sql ,params )
    db .commit ()


def q (sql ,params =()):
    return db .execute (sql ,params ).fetchall ()


def club_xp (club_id =1 ):
    return q ("SELECT xp FROM clubs WHERE id=?",(club_id ,))[0 ]['xp']


ex ("UPDATE users SET coins=100000 WHERE username IN ('alice146','bob146')")
ex ("INSERT INTO clubs (id,name,leader,privacy,member_count,founder,invite_code,xp,treasury) "
"VALUES (1,'Clube146','alice146','public',2,'alice146','CODE146AAA',0,100000)")
ex ("INSERT INTO club_members (club_id,username,role) VALUES "
"(1,'alice146','leader'),(1,'bob146','member')")

# --- 500#328: purga de reset/delete nao rearma XP de clube -----------
from core .db import get_db ,init_db ,delete_club_completely # noqa: E402
from blueprints .social import _club_daily_xp ,_club_event ,_club_join_xp # noqa: E402
from blueprints .user import _purge_club_references # noqa: E402

with get_db ()as conn :
    _club_join_xp (conn ,1 ,'bob146')
    _club_event (conn ,1 ,'bob146','join')
    _club_daily_xp (conn ,1 ,'poll')
    _club_event (conn ,1 ,'bob146','poll')
check (club_xp ()==10 ,'entrada+diario pagam 10 na 1a vez (500#328)')
with get_db ()as conn :
    _purge_club_references (conn ,'bob146')
check (not q ("SELECT 1 FROM club_events WHERE actor='bob146'"),
'purga apaga os eventos do autor (cenario do bug)')
with get_db ()as conn :
    _club_join_xp (conn ,1 ,'bob146')
    _club_daily_xp (conn ,1 ,'poll')
check (club_xp ()==10 ,'pos-purga entrada+diario nao repagam (500#328)')

# Check-in: mesmo apos purga e last_checkin limpo (voltar ao clube).
r =bob .post ('/clubs/1/checkin',json ={})
check (r .status_code ==200 and club_xp ()==12 ,'check-in paga +2')
with get_db ()as conn :
    _purge_club_references (conn ,'bob146')
ex ("UPDATE club_members SET last_checkin='' WHERE club_id=1 AND username='bob146'")
r =bob .post ('/clubs/1/checkin',json ={})
check (r .status_code ==409 and club_xp ()==12 ,
'check-in pos-purga no mesmo dia e 409 sem XP (500#328)')

# Doacao: teto diario de XP sobrevive a purga do doador.
r =alice .post ('/clubs/1/donate',json ={'amount':10000 })
check (r .status_code ==200 and r .get_json ()['xp_awarded']==500 ,
'doacao paga ate o teto diario de 500 XP')
with get_db ()as conn :
    _purge_club_references (conn ,'alice146')
r =alice .post ('/clubs/1/donate',json ={'amount':10000 })
check (r .status_code ==200 and r .get_json ()['xp_awarded']==0 ,
'doacao pos-purga nao repaga XP do dia (500#328)')

# Upgrade de XP: 3/dia mesmo apagando os eventos do autor.
for i in range (3 ):
    r =alice .post ('/clubs/1/treasury/upgrade',json ={'kind':'xp'})
    check (r .status_code ==200 ,f'upgrade de XP {i +1 }/3')
with get_db ()as conn :
    _purge_club_references (conn ,'alice146')
r =alice .post ('/clubs/1/treasury/upgrade',json ={'kind':'xp'})
check (r .status_code ==409 ,'4o upgrade de XP pos-purga e 409 (500#328)')

# Backfill: eventos antigos (pre-livro) viram marcas no boot.
ex ("INSERT INTO clubs (id,name,leader,privacy,member_count,founder,invite_code,xp,treasury) "
"VALUES (2,'Clube146B','alice146','public',1,'alice146','CODE146BBB',0,100000)")
ex ("INSERT INTO club_members (club_id,username,role) VALUES (2,'alice146','leader')")
today =datetime .datetime .now (datetime .timezone .utc ).strftime ('%Y-%m-%d')
ex ("INSERT INTO club_events (club_id,actor,kind,detail,created_at) VALUES "
"(2,'carol146','join','',?),"
"(2,'alice146','donate','5000',?),"
"(2,'alice146','upgrade','xp',?),"
"(2,'alice146','upgrade','xp',?),"
"(2,'alice146','upgrade','xp',?)",
(f'{today } 10:00:00',)*5 )
ex ("DELETE FROM club_xp_ledger WHERE club_id=2")
ex ("DELETE FROM schema_migrations WHERE version='club_xp_ledger_v1'")
init_db ()
with get_db ()as conn :
    _purge_club_references (conn ,'carol146')
    _club_join_xp (conn ,2 ,'carol146')
check (club_xp (2 )==0 ,'backfill: entrada antiga nao repaga pos-purga (500#328)')
r =alice .post ('/clubs/2/donate',json ={'amount':10000 })
check (r .status_code ==200 and r .get_json ()['xp_awarded']==0 ,
'backfill: teto de doacao antigo vale pos-purga (500#328)')
r =alice .post ('/clubs/2/treasury/upgrade',json ={'kind':'xp'})
check (r .status_code ==409 ,'backfill: 3 upgrades antigos barram o 4o (500#328)')

# Livro sem username em texto puro; apagar clube apaga o livro.
keys =[row ['ledger_key']for row in q ("SELECT ledger_key FROM club_xp_ledger")]
check (keys and all ('alice146'not in k and 'bob146'not in k 
and 'carol146'not in k for k in keys ),
'livro so guarda chave opaca, sem username (500#328)')
with get_db ()as conn :
    delete_club_completely (conn ,2 )
check (not q ("SELECT 1 FROM club_xp_ledger WHERE club_id=2"),
'apagar o clube apaga o livro dele (500#328)')

# --- 500#301: torneio sem resign de 1 lance/retroativo/sobreposto ----
now =datetime .datetime .now (datetime .timezone .utc ).replace (tzinfo =None )
fmt ='%Y-%m-%d %H:%M:%S'
for tid in (1 ,2 ):
    ex ("INSERT INTO club_tournaments (id,club_id,name,starts_at,ends_at,created_by,status) "
    "VALUES (?,1,?,?,?,'alice146','open')",
    (tid ,f'T{tid }',(now -datetime .timedelta (days =1 )).strftime (fmt ),
    (now +datetime .timedelta (days =1 )).strftime (fmt )))


def game (gid ,white ,black ,status ,winner ,plies ,created =None ,
game_type ='pvp'):
    ex ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,"
    "status,winner,history,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
    (gid ,white ,black ,white ,game_type ,status ,winner ,
    json .dumps (['e2e4']*plies ),
    (created or now ).strftime (fmt ),now .strftime (fmt )))


game ('t-resign1','alice146','bob146','resigned','white',1 )
game ('t-resign20','alice146','bob146','resigned','white',20 )
game ('t-mate10','alice146','bob146','checkmate','white',10 )
game ('t-draw10','alice146','bob146','draw_agreed','draw',10 )
game ('t-retro','alice146','bob146','checkmate','white',20 ,
created =now -datetime .timedelta (days =2 ))
game ('t-active','alice146','bob146','active','white',20 )
game ('t-self','alice146','alice146','checkmate','white',20 )
game ('t-bot','alice146','bob146','checkmate','white',20 ,
game_type ='bot')
detail =alice .get ('/clubs/1').get_json ()
tourneys ={t ['id']:t for t in detail .get ('extra',{}).get ('tournaments',[])}
standings ={s ['username']:s ['points']
for s in tourneys .get (1 ,{}).get ('standings',[])}
check (standings =={'alice146':2.5 ,'bob146':0.5 },
f'torneio: so resign20+mate10+empate10 pontuam ({standings }) (500#301)')
check (tourneys .get (2 ,{}).get ('standings')==[],
'torneio sobreposto nao repontua a mesma partida (500#301)')

# --- 500#258: editar/denunciar mensagem direta ------------------------
ex ("INSERT INTO friend_requests (sender,recipient,status) "
"VALUES ('alice146','bob146','accepted')")
ex ("INSERT INTO messages (sender,recipient,content) VALUES "
"('alice146','bob146','oi'),('bob146','alice146','ola')")
mine =q ("SELECT id FROM messages WHERE sender='alice146'")[0 ]['id']
theirs =q ("SELECT id FROM messages WHERE sender='bob146'")[0 ]['id']
r =alice .post (f'/messages/{theirs }/edit',json ={'content':'hack'})
r2 =alice .post ('/messages/999999/edit',json ={'content':'hack'})
check (r .status_code ==r2 .status_code ==404 
and q ("SELECT content FROM messages WHERE id=?",(theirs ,))[0 ]['content']=='ola',
'editar alheia = 404 indistinto, sem mudar (500#258)')
for payload in ({'content':''},{'content':'x'*501 },
{'content':'oi\u202e'},{'content':42 },{}):
    r =alice .post (f'/messages/{mine }/edit',json =payload )
    check (r .status_code ==400 ,f'editar invalido {str (payload )[:24 ]} e 400')
r =alice .post (f'/messages/{mine }/edit',json ={'content':'oi'})
check (r .status_code ==200 and r .get_json ()['edited']is False 
and not q ("SELECT edited_at FROM messages WHERE id=?",(mine ,))[0 ]['edited_at'],
'editar p/ mesmo texto e no-op sem edited_at (500#258)')
r =alice .post (f'/messages/{mine }/edit',json ={'content':'oi, corrigido'})
row =q ("SELECT content, edited_at FROM messages WHERE id=?",(mine ,))[0 ]
check (r .status_code ==200 and r .get_json ()['edited']is True 
and row ['content']=='oi, corrigido'and row ['edited_at'],
'autor edita e edited_at fica gravado (500#258)')
msgs =alice .get ('/messages?friend=bob146&user=alice146').get_json ()['messages']
edited =[m for m in msgs if m ['id']==mine ]
check (edited and edited [0 ]['edited_at'],
'GET anuncia edited_at da mensagem editada (500#258)')

r =alice .post (f'/messages/{mine }/report',json ={})
r2 =alice .post ('/messages/999999/report',json ={})
check (r .status_code ==r2 .status_code ==404 ,
'denunciar a propria/inexistente = 404 indistinto (500#258)')
r =alice .post (f'/messages/{theirs }/report',
json ={'reason':'spam\u202e'})
check (r .status_code ==400 ,'motivo com bidi e 400 (500#258)')
r =alice .post (f'/messages/{theirs }/report',json ={'reason':'spam'})
check (r .status_code ==200 and r .get_json ()['already_reported']is False ,
'destinataria denuncia a recebida (500#258)')
r =alice .post (f'/messages/{theirs }/report',json ={'reason':'de novo'})
check (r .status_code ==200 and r .get_json ()['already_reported']is True 
and len (q ("SELECT 1 FROM message_reports WHERE message_id=?",
(theirs ,)))==1 ,
'denuncia repetida e idempotente, 1 linha (500#258)')
# Autor apaga a denunciada: snapshot sobrevive.
r =bob .post (f'/messages/{theirs }/delete',json ={})
check (r .status_code ==200 
and q ("SELECT content_snapshot FROM message_reports WHERE message_id=?",
(theirs ,))[0 ]['content_snapshot']=='ola',
'snapshot da denuncia sobrevive ao delete do autor (500#258)')
# Fila so p/ admin; anonimo e nao-admin veem 404.
check (alice .get ('/admin/message-reports').status_code ==404 ,
'nao-admin nao ve a fila de denuncias (500#258)')
_anon =app .test_client ().get ('/admin/message-reports')
check (_anon .status_code in (401 ,404 )and not _anon .get_json ().get ('reports'),
'anonimo nao ve a fila de denuncias (500#258)')
ex ("UPDATE users SET is_admin=1 WHERE username='alice146'")
r =alice .get ('/admin/message-reports')
reports =r .get_json ().get ('reports',[])if r .status_code ==200 else []
check (r .status_code ==200 and reports 
and reports [0 ]['reported_user']=='bob146'
and reports [0 ]['content_snapshot']=='ola'
and reports [0 ]['reason']=='spam',
'admin le a fila com snapshot e motivo (500#258)')

# --- Borda/dados corrompidos -------------------------------------------
# Backfill com actor/kind em BLOB, detail lixo e data ilegivel nao
# derruba o boot e a marca de entrada em BLOB vale pos-purga.
ex ("INSERT INTO clubs (id,name,leader,privacy,member_count,founder,invite_code,xp) "
"VALUES (3,'Clube146C','alice146','public',1,'alice146','CODE146CCC',0)")
ex ("INSERT INTO club_events (club_id,actor,kind,detail,created_at) VALUES "
"(3,CAST('dave146' AS BLOB),CAST('join' AS BLOB),'',?),"
"(3,'alice146','donate','lixo',?),"
"(3,'alice146','checkin','','data-lixo'),"
"(3,'alice146','upgrade',CAST('xp' AS BLOB),?)",
(f'{today } 10:00:00',f'{today } 10:00:00',f'{today } 10:00:00'))
ex ("DELETE FROM schema_migrations WHERE version='club_xp_ledger_v1'")
init_db ()
with get_db ()as conn :
    _purge_club_references (conn ,'dave146')
    _club_join_xp (conn ,3 ,'dave146')
check (club_xp (3 )==0 ,
'backfill BLOB: entrada nao repaga pos-purga (500#328)')
# Historico lixo no torneio nao pontua nem derruba o payload.
ex ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,"
"status,winner,history,created_at,updated_at) VALUES "
"('t-lixo','alice146','bob146','alice146','pvp','checkmate','white',"
"'nao-json',?,?)",(now .strftime (fmt ),now .strftime (fmt )))
detail =alice .get ('/clubs/1').get_json ()
standings ={s ['username']:s ['points']for s in 
{t ['id']:t for t in detail ['extra']['tournaments']}[1 ]['standings']}
check (standings =={'alice146':2.5 ,'bob146':0.5 },
'torneio: historico lixo nao pontua (500#301)')

print ('ERROS:',errors if errors else 'nenhum')
sys .exit (1 if errors else 0 )
