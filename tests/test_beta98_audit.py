"""Beta 99: campos de texto gravados/exibidos exigem string de verdade.

Antes, vários endpoints faziam ``str(data.get(...))`` — JSON lista/dict
virava a repr do Python ("['x']", "{'a': 1}") gravada como nome de
exibição, bio, nome/descrição de clube, conteúdo de mensagem (amigo,
clube e guerra), apelido/título de membro e textos das configurações do
clube; no cadastro, a senha da conta nova podia ser essa repr. Agora o
não-texto é recusado (400) ou tratado como vazio conforme o campo, com
o ``text_field`` único de core/sanitize.py.

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta98.db python3 tests/test_beta98_audit.py
"""
import os ,sys ,json 
sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .dirname (os .path .abspath (__file__ )))
import xadrez 
from _csrf_client import install as _install 
from core .db import get_db 
from core .security import limiter 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

app =_install (xadrez .app );errors =[];PASSWORD ='Capy!9876'
def check (c ,l ):
    print (('ok   'if c else 'FALHA'),l )
    if not c :errors .append (l )
def reg (name ):
    limiter ._requests .clear ();c =app .test_client ()
    r =c .post ('/register',json ={'username':name ,'password':PASSWORD });assert r .status_code ==200 ,(r .status_code ,r .get_json ())
    limiter ._requests .clear ();return c 
def root ():
    return os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
def read (*p ):return open (os .path .join (root (),*p ),encoding ='utf-8').read ()

alice =reg ('alice98');bob =reg ('bob98')
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins=10000 WHERE username='alice98'")

    # Cadastro/login: senha não-texto não cria conta nem entra (antes: repr como senha)
limiter ._requests .clear ()
r =app .test_client ().post ('/register',json ={'username':'carol98','password':['Capy!9876']})
check (r .status_code ==400 ,'cadastro com senha lista recusado')
with get_db ()as conn :
    check (conn .execute ("SELECT 1 FROM users WHERE username='carol98'").fetchone ()is None ,'conta nao criada com senha lista')
limiter ._requests .clear ()
r =app .test_client ().post ('/login',json ={'username':'alice98','password':{'p':PASSWORD }})
check (r .status_code ==401 ,'login com senha dict recusado sem 500')
limiter ._requests .clear ()
r =app .test_client ().post ('/register',json ={'username':['dave98'],'password':PASSWORD })
check (r .status_code ==400 ,'cadastro com username lista recusado')

# Nome de exibição e bio não-texto: 400 e nada gravado
limiter ._requests .clear ()
r =alice .post ('/profile/name',json ={'display_name':['Nome']})
check (r .status_code ==400 ,'display_name lista recusado')
limiter ._requests .clear ()
r =alice .post ('/profile/bio',json ={'bio':{'b':'x'}})
check (r .status_code ==400 ,'bio dict recusada')
with get_db ()as conn :
    row =conn .execute ("SELECT display_name, bio FROM users WHERE username='alice98'").fetchone ()
    check (row ['display_name']in (None ,'')and row ['bio']in (None ,''),'repr nao gravada em nome/bio')
    # Fluxo normal continua: bio em texto grava
limiter ._requests .clear ()
r =alice .post ('/profile/bio',json ={'bio':'jogo de xadrez'})
check (r .status_code ==200 and r .get_json ().get ('bio')=='jogo de xadrez','bio em texto grava')

# Clube: nome não-texto recusado; clube válido criado para os demais testes
limiter ._requests .clear ()
r =alice .post ('/clubs/create',json ={'name':['Clube'],'description':'','privacy':'public'})
check (r .status_code ==400 ,'nome de clube lista recusado')
limiter ._requests .clear ()
r =alice .post ('/clubs/create',json ={'name':'Clube98','description':'desc','privacy':'public'})
check (r .status_code ==200 ,'clube valido criado')
club_id =r .get_json ().get ('club_id')
check (bool (club_id ),'club_id presente')

# Mensagem de clube não-texto: 400; texto válido posta
limiter ._requests .clear ()
r =alice .post (f'/clubs/{club_id }/message',json ={'content':['spam']})
check (r .status_code ==400 ,'mensagem de clube lista recusada')
limiter ._requests .clear ()
r =alice .post (f'/clubs/{club_id }/message',json ={'content':'ola clube'})
check (r .status_code ==200 ,'mensagem de clube em texto posta')
with get_db ()as conn :
    msgs =[m [0 ]for m in conn .execute ("SELECT content FROM club_messages WHERE club_id=?",(club_id ,)).fetchall ()]
    check (msgs ==['ola clube'],'so a mensagem em texto foi gravada')

    # Configurações do clube: campo de texto não-texto recusado sem escrita parcial
limiter ._requests .clear ()
r =alice .post (f'/clubs/{club_id }/settings',json ={'description':['x'],'slogan':'novo slogan'})
check (r .status_code ==400 ,'settings com descricao lista recusado')
with get_db ()as conn :
    row =conn .execute ("SELECT description, slogan FROM clubs WHERE id=?",(club_id ,)).fetchone ()
    check (row ['description']=='desc'and (row ['slogan']or '')!='novo slogan','settings recusado nao grava nada')

    # Apelido de membro não-texto recusado
limiter ._requests .clear ()
r =alice .post (f'/clubs/{club_id }/members/profile',json ={'username':'alice98','nickname':['ape']})
check (r .status_code ==400 ,'apelido lista recusado')

# Mensagem entre amigos: conteúdo não-texto recusado (com sender, como o cliente real)
limiter ._requests .clear ()
alice .post ('/friends/request',json ={'recipient':'bob98'})
limiter ._requests .clear ()
bob .post ('/friends/respond',json ={'sender':'alice98','accept':True })
limiter ._requests .clear ()
r =alice .post ('/messages',json ={'sender':'alice98','recipient':'bob98','content':['spam']})
check (r .status_code ==400 ,'DM lista recusada')
limiter ._requests .clear ()
r =alice .post ('/messages',json ={'sender':'alice98','recipient':'bob98','content':'oi bob'})
check (r .status_code ==200 ,'DM em texto envia')
limiter ._requests .clear ()
r =bob .get ('/messages?user=bob98&friend=alice98')
contents =[m .get ('content')for m in (r .get_json ()or {}).get ('messages',[])]
check (contents ==['oi bob'],'so a DM em texto chegou')

# Senha de clube não-texto no join: 403 (senha incorreta), nunca 500
limiter ._requests .clear ()
r =bob .post ('/clubs/join',json ={'club_id':club_id ,'password':['x']})
check (r .status_code in (200 ,400 ,403 ),'join com senha lista nao e 500 (clube publico ignora a senha)')

# Apelido válido + título inválido na mesma chamada: nada é gravado (conf. 3x)
limiter ._requests .clear ()
r =alice .post (f'/clubs/{club_id }/members/profile',json ={'username':'alice98','nickname':'ape98','title':['x']})
check (r .status_code ==400 ,'titulo lista recusado com apelido valido junto')
with get_db ()as conn :
    nick =conn .execute ("SELECT nickname FROM club_members WHERE club_id=? AND username='alice98'",(club_id ,)).fetchone ()[0 ]
    check ((nick or '')!='ape98','apelido nao gravado quando o titulo e invalido')

    # Versão beta100 em todo lugar
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta100')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'SW v98')
check (f'?v={ASSET_V}'in read ('templates','index.html','index.html'),'assets beta100')
if errors :print (f'\n{len (errors )} falha(s): {errors }');sys .exit (1 )
print ('\nBeta98 OK')
