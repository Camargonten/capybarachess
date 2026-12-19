"""Beta 94: BLOB em textos dos payloads sociais + privacy comparada crua.

Backend (todos reproduzidos por HTTP antes da correção, com 500):
1. Usuário com avatar/display_name/active_frame/active_banner em BLOB
   derrubava /ranking/online e /friends (avatar cru no payload).
2. Clube com textos em BLOB (anúncio, slogan, tag, boas-vindas, regras,
   notas, watchlist, accent, fundador, destaque, código de convite)
   derrubava /clubs/<id>; nome/tag/líder em BLOB derrubavam /clubs/ranking.
3. Membro com nickname/title/avatar/frame em BLOB, mensagem do clube com
   content/sent_at em BLOB e partida com updated_at em BLOB (live/recent
   via dict(r) cru) derrubavam /clubs/<id>.
4. Notificações (amigo/revanche/presente), mensagens, desafios diretos,
   convites de clube (dict(r) cru), chat da partida e ranking clássico
   (nome do jogador) tinham os mesmos campos crus.
5. privacy do clube em BLOB comparada crua: BLOB 'public' virava privado
   no detalhe/seguir; BLOB 'private_password' pulava a senha no join
   (fail-open) e 'private_approval' entrava direto sem pedido.
6. Export CSV de membros escrevia "b'...'" na célula com BLOB.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta94.db python3 tests/test_beta94_audit.py
"""
import os 
import sqlite3 
import sys 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .dirname (os .path .abspath (__file__ )))

import xadrez # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
from core .db import get_db # noqa: E402
from core .security import limiter # noqa: E402
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

BASE_DIR =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
app =_install_csrf_client (xadrez .app )
errors =[]
PASSWORD ='capy!1234'
B =sqlite3 .Binary 


def read (*parts ):
    return open (os .path .join (BASE_DIR ,*parts ),encoding ='utf-8').read ()


def check (condition ,label ):
    print (('ok   'if condition else 'FALHA'),label )
    if not condition :
        errors .append (label )


def client ():
    limiter ._requests .clear ()
    return app .test_client ()


def register (c ,username ):
    r =c .post ('/register',json ={'username':username ,'password':PASSWORD })
    assert r .status_code ==200 ,(username ,r .status_code ,r .get_json ())
    limiter ._requests .clear ()
    return r 


def sql (statement ,params =()):
    with get_db ()as conn :
        conn .execute ("BEGIN IMMEDIATE")
        conn .execute (statement ,params )
        conn .commit ()
    limiter ._requests .clear ()


def blob_col (table ,col ,value ,where ,params =()):
    sql (f"UPDATE {table } SET {col } = CAST(? AS BLOB) WHERE {where }",(value ,*params ))


    # --- versão ---
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'SW cache v94')
check (f'?v={ASSET_V}'in read ('static','sw.js'),'SW precache beta94')

alice =client ();register (alice ,'audit94a')
bob =client ();register (bob ,'audit94b')
sql ("UPDATE users SET coins = 5000")

r =alice .post ('/friends/request',json ={'recipient':'audit94b'})
check (r .status_code ==200 ,'pedido de amizade enviado')
r =bob .post ('/friends/respond',json ={'sender':'audit94a','accept':True })
check (r .status_code ==200 ,'amizade aceita')

r =alice .post ('/clubs/create',json ={'name':'Clube Audit 94','badge_id':2 })
check (r .status_code ==200 ,f'clube criado ({r .status_code })')
club_id =r .get_json ()['club_id']
r =bob .post ('/clubs/join',json ={'club_id':club_id })
check (r .status_code ==200 ,'bob entra no clube')
r =alice .post (f'/clubs/{club_id }/message',json ={'content':'oi clube 94'})
check (r .status_code ==200 ,'mensagem no clube enviada')

r =alice .post ('/game/create',json ={'mode':'bot','color':'white','bot_number':1 ,
'bot_rating':500 ,'rated':False ,'time_control':'180,2'})
check (r .status_code ==200 ,'partida contra bot criada')
gid =r .get_json ()['game_id']

r =alice .post ('/messages',json ={'sender':'audit94a','recipient':'audit94b','content':'oi bob 94'})
check (r .status_code ==200 ,'mensagem direta enviada')

# --- 1: usuário do bob com textos em BLOB ---
for col ,val in [('avatar','x'),('active_frame','f'),('active_banner','b'),
('display_name','Bob94'),('bio','bio'),('country_code','BR')]:
    blob_col ('users',col ,val ,"username = 'audit94b'")
r =alice .get ('/ranking/online')
check (r .status_code ==200 ,f'/ranking/online 200 com textos BLOB (veio {r .status_code })')
r =alice .get ('/friends')
check (r .status_code ==200 ,f'/friends 200 com avatar BLOB (veio {r .status_code })')
bob_row =next ((u for u in r .get_json ()['friend_details']if u ['username']=='audit94b'),None )
check (bob_row is not None and bob_row ['display_name']=='Bob94',
'amigo BLOB decodificado no payload')
r =alice .get ('/users/search?q=audit94b')
check (r .status_code ==200 ,f'/users/search 200 com BLOB (veio {r .status_code })')
r =alice .get (f'/clubs/{club_id }')
check (r .status_code ==200 ,f'/clubs/<id> 200 com avatar BLOB do membro (veio {r .status_code })')

# --- 2: textos do clube em BLOB ---
for col ,val in [('announcement','aviso'),('slogan','lema'),('tag','TAG94'),
('welcome_message','bem-vindo'),('rules','regras'),
('officer_notes','notas'),('watchlist','vigia'),
('accent','amber'),('founder','audit94a'),
('featured_member','audit94b'),('invite_code','COD94'),
('name','Clube Audit 94'),('description','desc'),
('leader','audit94a'),('privacy','public')]:
    blob_col ('clubs',col ,val ,'id = ?',(club_id ,))
r =alice .get (f'/clubs/{club_id }')
check (r .status_code ==200 ,f'/clubs/<id> 200 com textos do clube BLOB (veio {r .status_code })')
r =bob .get (f'/clubs/{club_id }')
check (r .status_code ==200 ,'detalhe do clube 200 para o outro membro')
r =alice .get ('/clubs/ranking')
check (r .status_code ==200 ,f'/clubs/ranking 200 com nome BLOB (veio {r .status_code })')
r =alice .get ('/clubs/list')
check (r .status_code ==200 ,'/clubs/list 200')

# --- 3: membro/mensagem/partida em BLOB ---
blob_col ('club_members','nickname','nick94',"username = 'audit94b' AND club_id = ?",(club_id ,))
blob_col ('club_members','title','tit94',"username = 'audit94b' AND club_id = ?",(club_id ,))
r =alice .get (f'/clubs/{club_id }')
check (r .status_code ==200 ,f'/clubs/<id> 200 com nickname/title BLOB (veio {r .status_code })')
r =alice .get (f'/clubs/{club_id }/export.csv')
check (r .status_code ==200 and b"b'"not in r .data ,'export CSV sem "b\'...\'" de BLOB')
blob_col ('club_messages','content','oi clube 94','club_id = ?',(club_id ,))
blob_col ('games','updated_at','2026-01-01 00:00:00','id = ?',(gid ,))
r =alice .get (f'/clubs/{club_id }')
check (r .status_code ==200 ,f'/clubs/<id> 200 com content/updated_at BLOB (veio {r .status_code })')

# --- 4: mensagens/notificações/chat/ranking clássico com BLOB ---
blob_col ('messages','content','oi bob 94',"sender = 'audit94a'")
r =bob .get ('/messages?friend=audit94a&user=audit94b')
check (r .status_code ==200 ,f'/messages 200 com content BLOB (veio {r .status_code })')
blob_col ('users','display_name','Bob94',"username = 'audit94b'")
# Chat da partida só existe em PvP (bot responde 400 de propósito);
# PvP exige conta Google vinculada, como no fluxo real.
sql ("UPDATE users SET google_sub = 'g94' WHERE username = 'audit94a'")
r =alice .post ('/game/create',json ={'mode':'pvp','color':'white','time_control':'180,2'})
check (r .status_code ==200 ,'partida PvP criada para o chat')
pvp_gid =r .get_json ()['game_id']
# Beta 131: waiting nao aceita chat (Beta 130); bob ja esta em outra
# partida ativa do fixture, entao ativa esta direto no banco.
sql ("UPDATE games SET status = 'active', white_user = 'audit94a', black_user = 'audit94b' WHERE id = ?",(pvp_gid ,))
r =alice .post (f'/game/{pvp_gid }/chat',json ={'message':'oi no chat 94'})
check (r .status_code ==200 ,f'chat da partida enviado (veio {r .status_code })')
blob_col ('game_chat','message','oi no chat 94','game_id = ?',(pvp_gid ,))
r =alice .get (f'/game/{pvp_gid }/chat')
check (r .status_code ==200 ,f'chat da partida 200 com message BLOB (veio {r .status_code })')
r =alice .get ('/notifications')
check (r .status_code ==200 ,'/notifications 200')
r =alice .get ('/classic/ranking?mode=blitz&language=pt')
check (r .status_code ==200 ,f'/classic/ranking 200 (veio {r .status_code })')

# --- 5: privacy em BLOB não pula senha nem vira privado ---
blob_col ('clubs','privacy','private_password','id = ?',(club_id ,))
sql ("UPDATE clubs SET password_hash = ? WHERE id = ?",(
__import__ ('werkzeug.security',fromlist =['generate_password_hash']).generate_password_hash ('clube!123'),club_id ))
carol =client ();register (carol ,'audit94c')
r =carol .post ('/clubs/join',json ={'club_id':club_id ,'password':'errada!1'})
check (r .status_code ==403 ,f'join com privacy BLOB exige a senha (veio {r .status_code })')
r =carol .post ('/clubs/join',json ={'club_id':club_id ,'password':'clube!123'})
check (r .status_code ==200 ,f'join com senha certa e privacy BLOB entra (veio {r .status_code })')
blob_col ('clubs','privacy','public','id = ?',(club_id ,))
r =carol .get (f'/clubs/{club_id }')
check (r .status_code ==200 ,'detalhe público com privacy BLOB abre a prévia')

print ()
if errors :
    print (f'{len (errors )} FALHA(S):')
    for label in errors :
        print (' -',label )
    sys .exit (1 )
print ('Beta 94: todos os checks passaram.')
