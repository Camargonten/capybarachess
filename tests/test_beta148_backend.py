"""Beta 148 (backend social/jogo): opt-out de desafio direto
(500#244) e mute no chat da partida (500#147).

Antes: desafio direto so barrava bloqueio (Beta 147), sem
preferencia de nao receber; chat da partida tinha filtro bidi e
bloqueio, sem mute (silenciar sem desfazer amizade/DM).
DATABASE_PATH=/tmp/b148back.db python3 tests/test_beta148_backend.py
"""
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
'APP_VERSION beta.204 (integrador sobe)')

from core .db import direct_challenges_opted_out_value # noqa: E402

check ([direct_challenges_opted_out_value (v )for v in 
(None ,False ,0 ,0.0 ,'',b'','0',b'0','false')]
==[False ]*9 
and all (direct_challenges_opted_out_value (v )for v in 
(True ,1 ,-1 ,0.5 ,float ('nan'),'1',b'1','true',
'lixo',b'\xff\xfe',object ())),
'leitura do opt-out saneia bool/BLOB/lixo fail-closed (500#244)')

from _csrf_client import install # noqa: E402
from xadrez import create_app # noqa: E402

app =install (create_app ())
app .config ['TESTING']=True 
alice =app .test_client ()
bob =app .test_client ()
carol =app .test_client ()
for client ,name in ((alice ,'alice148'),(bob ,'bob148'),
(carol ,'carol148')):
    check (client .post ('/register',json ={
    'username':name ,'password':'senha-forte-148'}).status_code ==200 ,
    f'registro {name }')
db =sqlite3 .connect (os .environ ['DATABASE_PATH'])
db .row_factory =sqlite3 .Row 


def ex (sql ,params =()):
    db .execute (sql ,params )
    db .commit ()


def q (sql ,params =()):
    return db .execute (sql ,params ).fetchall ()


    # Desafio direto exige Google vinculado e destinatario online.
for name in ('alice148','bob148','carol148'):
    ex ("UPDATE users SET google_sub=? WHERE username=?",(f'sub-{name }',name ))
    ex ("INSERT INTO user_presence (username) VALUES (?)",(name ,))
    # Beta 159 (500#244): desafio direto exige amizade confirmada.
ex ("INSERT INTO friend_requests (sender, recipient, status) "
"VALUES ('bob148', 'alice148', 'accepted')")

# --- 500#244: opt-out de desafio direto -------------------------------
anon =app .test_client ()
r =anon .get ('/challenges/direct/opt-out')
check (r .status_code ==401 ,
'opt-out exige autenticacao (hook global responde antes da rota)')
check (alice .get ('/challenges/direct/opt-out').get_json ()=={'opt_out':False },
'padrao aceita desafio direto (500#244)')
for body in ({'opt_out':1 },{'opt_out':'true'},{},{'opt_out':True ,'x':1 }):
    r =alice .post ('/challenges/direct/opt-out',json =body )
    check (r .status_code ==400 
    and r .get_json ().get ('error_code')=='invalid_data',
    f'corpo invalido recusado sem gravar: {body !r }')
check (alice .post ('/challenges/direct/opt-out',
json =['opt_out']).status_code ==400 ,
'corpo nao-objeto recusado (hook global)')
check (alice .get ('/challenges/direct/opt-out').get_json ()=={'opt_out':False },
'corpo invalido nao mudou a preferencia')

r =bob .post ('/challenges/direct',json ={'recipient':'alice148'})
check (r .status_code ==200 ,'desafio passa com opt-out desligado')
pending_id =r .get_json ()['challenge_id']
r =alice .post ('/challenges/direct/opt-out',json ={'opt_out':True })
check (r .status_code ==200 and r .get_json ().get ('opt_out')is True 
and alice .get ('/challenges/direct/opt-out').get_json ()=={'opt_out':True },
'ligar opt-out persiste (500#244)')
check (q ("SELECT status FROM direct_challenges WHERE id=?",
(pending_id ,))[0 ]['status']=='expired',
'ligar opt-out expira convite pendente recebido, sem cooldown '
'de recusa p/ o remetente (500#244)')
r_optout =bob .post ('/challenges/direct',json ={'recipient':'alice148'})
r_offline =bob .post ('/challenges/direct',json ={'recipient':'ninguem148'})
check (r_optout .status_code ==404 and r_offline .status_code ==404 
and r_optout .get_json ()==r_offline .get_json ()
and 'error_code'not in r_optout .get_json (),
'opt-out responde o mesmo 404 de offline, sem revelar (500#244)')
check (not q ("SELECT 1 FROM direct_challenges WHERE recipient='alice148'"
" AND status='pending'"),
'desafio barrado nao cria convite')
check (alice .post ('/challenges/direct/opt-out',
json ={'opt_out':False }).status_code ==200 ,
'desligar opt-out')
r =bob .post ('/challenges/direct',json ={'recipient':'alice148'})
check (r .status_code ==200 ,'desafio volta a passar apos desligar')
bob .post ('/challenges/direct/cancel',
json ={'challenge_id':r .get_json ()['challenge_id']})

# Valor corrompido (BLOB lixo) nao reabre a caixa; rota regrava limpo.
ex ("UPDATE users SET direct_challenges_opt_out=CAST('lixo' AS BLOB)"
" WHERE username='alice148'")
check (alice .get ('/challenges/direct/opt-out').get_json ()=={'opt_out':True }
and bob .post ('/challenges/direct',
json ={'recipient':'alice148'}).status_code ==404 ,
'opt-out em BLOB lixo vale fail-closed (500#244)')
alice .post ('/challenges/direct/opt-out',json ={'opt_out':False })
ex ("UPDATE users SET direct_challenges_opt_out=NULL WHERE username='alice148'")
check (alice .get ('/challenges/direct/opt-out').get_json ()=={'opt_out':False },
'opt-out NULL legado aceita desafio')

# --- 500#147: mute no chat da partida ---------------------------------
r =anon .post ('/users/mute',json ={'username':'bob148'})
check (r .status_code ==401 ,'mute exige autenticacao (hook global)')
check (alice .post ('/users/mute',json ={'username':'alice148'}).status_code ==400 ,
'nao silencia a si mesmo')
r =alice .post ('/users/mute',json ={'username':'ninguem148'})
check (r .status_code ==404 
and r .get_json ().get ('error_code')=='user_not_found',
'silenciar inexistente da 404 com error_code')
ex ("INSERT INTO friend_requests (sender, recipient, status)"
" VALUES ('alice148','bob148','accepted')")
check (alice .post ('/users/mute',json ={'username':'bob148'}).status_code ==200 
and alice .post ('/users/mute',json ={'username':'BOB148'}).status_code ==200 
and len (q ("SELECT 1 FROM user_mutes WHERE muter='alice148'"))==1 ,
'silenciar e idempotente e resolve caixa (500#147)')
check (alice .get ('/users/muted').get_json ().get ('muted')==['bob148']
and bob .get ('/users/muted').get_json ().get ('muted')==[],
'lista de silenciados e so do dono')
check (q ("SELECT 1 FROM friend_requests WHERE status='accepted'"
" AND sender='alice148' AND recipient='bob148'")
and alice .post ('/messages',json ={
'sender':'alice148','recipient':'bob148',
'content':'oi'}).status_code ==200 
and bob .post ('/messages',json ={
'sender':'bob148','recipient':'alice148',
'content':'oi'}).status_code ==200 ,
'mute nao desfaz amizade nem barra DM (diferente do bloqueio)')
r =bob .post ('/challenges/direct',json ={'recipient':'alice148'})
check (r .status_code ==200 ,'mute nao barra desafio direto')
bob .post ('/challenges/direct/cancel',
json ={'challenge_id':r .get_json ()['challenge_id']})

ex ("INSERT INTO games (id, white_user, black_user, creator_user, game_type,"
" status) VALUES ('mute148','alice148','bob148','alice148','pvp','active')")
ex ("INSERT INTO game_chat (game_id, sender, message) VALUES"
" ('mute148','bob148','provocacao'),('mute148','alice148','gg'),"
" ('mute148','bob148','de novo')")
msgs =alice .get ('/game/mute148/chat').get_json ()['messages']
check ([m ['message']for m in msgs ]==['gg'],
'chat da partida esconde o silenciado p/ quem silenciou (500#147)')
msgs =bob .get ('/game/mute148/chat').get_json ()['messages']
check ([m ['message']for m in msgs ]==['provocacao','gg','de novo'],
'silenciado segue vendo e enviando normalmente')
check (carol .get ('/game/mute148/chat').status_code ==403 ,
'terceiro nao le o chat da partida')

# Mute gravado em BLOB tambem vale e sai pelo unmute.
alice .post ('/users/unmute',json ={'username':'bob148'})
ex ("INSERT INTO user_mutes (muter, muted)"
" VALUES (CAST('alice148' AS BLOB), CAST('bob148' AS BLOB))")
msgs =alice .get ('/game/mute148/chat').get_json ()['messages']
check ([m ['message']for m in msgs ]==['gg'],
'mute em BLOB tambem esconde no chat (500#147)')
check (alice .post ('/users/unmute',json ={'username':'bob148'}).status_code ==200 
and alice .get ('/users/muted').get_json ().get ('muted')==[],
'dessilenciar remove ate a linha em BLOB')
msgs =alice .get ('/game/mute148/chat').get_json ()['messages']
check (len (msgs )==3 ,'apos dessilenciar o chat volta inteiro')

# Teto de mutes: novo barra com 429, repetir existente segue 200.
alice .post ('/users/mute',json ={'username':'bob148'})
for i in range (499 ):
    ex ("INSERT INTO user_mutes (muter, muted) VALUES ('alice148', ?)",
    (f'fake148-{i }',))
r =alice .post ('/users/mute',json ={'username':'carol148'})
check (r .status_code ==429 
and r .get_json ().get ('error_code')=='rate_limited',
'teto de 500 mutes barra novo com 429')
check (alice .post ('/users/mute',json ={'username':'bob148'}).status_code ==200 ,
'repetir mute existente no teto segue idempotente')
ex ("DELETE FROM user_mutes WHERE muted LIKE 'fake148-%'")

from blueprints .user import (# noqa: E402
_ACCOUNT_PURGE_COMMON ,_ACCOUNT_PURGE_DELETE_ONLY )
check (('user_mutes','muter')in _ACCOUNT_PURGE_COMMON 
and ('user_mutes','muted')in _ACCOUNT_PURGE_DELETE_ONLY ,
'purga de conta limpa user_mutes (reset preserva mute alheio)')

print ()
if errors :
    print (f'{len (errors )} FALHA(S):',errors )
    sys .exit (1 )
print ('TODOS OS TESTES PASSARAM')
