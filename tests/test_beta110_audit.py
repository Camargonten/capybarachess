"""Beta 110 (revisão contínua 15 min): auditoria profunda — auth/sessão.

Correções provadas aqui (reproduzidas antes na sonda /tmp/probe110.py
sobre a base Beta 109):
1. MELHORIAS_300 #165: remember-token restaurava a sessão também em
   /login e /register — senha errada devolvia 401 com a sessão já
   autenticada e o token rotacionado. Login/cadastro não restauram mais.
2. MELHORIAS_300 #167: listas de prefixos de API divergiam entre os
   handlers 404/Exception — 405 em /missions, /account etc. vinha HTML.
3. MELHORIAS_300 #168: request_id do 500 não ia ao log; path sem sanitizar.
4. MELHORIAS_300 #155: inventory ia como string JSON e achievements
   truncava em 100 em silêncio escondendo o selo mais recente. Agora
   lista de verdade + achievements_total/truncated explícitos.
5. Senha legada em texto puro nunca trocava (403 com a senha certa).
6. username/google_sub em BLOB: login 401 com a senha certa e comparações
   do Google/detect_country falhando. CAST + decodificação nas rotas auth.
7. MELHORIAS_300 #161: auth_me limpava a sessão mas não o cookie
   persistente. #158: helper único de encerrar sessão. #156: SELECT do
   login enxuto e rowcount conferido. #164: cobertura de
   PUBLIC_ENDPOINTS/OWNER_FIELDS (entrada morta user.match_result fora).
8. MELHORIAS_300 #151 conferido já corrigido (Beta 98): register/login
   recusam não-texto sem gravar repr.

Rode contra banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta111.db python3 tests/test_beta111_audit.py
"""
import os ,sys ,json 
sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .dirname (os .path .abspath (__file__ )))
import xadrez 
from _csrf_client import install as _install 
from core .db import get_db 
from core .security import limiter 
import blueprints .auth as A 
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
def read (*parts ):
    with open (os .path .join (os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))),*parts ),encoding ='utf-8')as f :
        return f .read ()
def reg (name ):
    limiter ._requests .clear ();c =app .test_client ()
    r =c .post ('/register',json ={'username':name ,'password':PASSWORD })
    assert r .status_code ==200 ,(name ,r .status_code ,r .get_json ())
    limiter ._requests .clear ();return c 
def post (c ,path ,js ):
    limiter ._requests .clear ();return c .post (path ,json =js )
def get (c ,path ):
    limiter ._requests .clear ();return c .get (path )
def sql (q ,args =()):
    with get_db ()as conn :return conn .execute (q ,args ).fetchall ()

check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'shell-{SW_V}'in read ('static','sw.js'),'SW v110')

# --- #165 login/cadastro não restauram pelo remember --------------------
alice =reg ('alice110')
remember =alice .get_cookie ('capybara_remember').value 
c =app .test_client ();c .set_cookie ('capybara_remember',remember )
r =post (c ,'/login',{'username':'alice110','password':'Errada!123'})
cookies =r .headers .getlist ('Set-Cookie')
check (r .status_code ==401 and not any (x .startswith ('session=')and 'session=;'not in x for x in cookies )
and not any (x .startswith ('capybara_remember=')and remember not in x for x in cookies ),
'#165 login errado: 401 sem sessão restaurada nem rotação do token')
# controle: o remember continua válido na próxima página (é a função dele)
r2 =get (c ,'/auth/me')
check (r2 .status_code ==200 and r2 .get_json ()['username']=='alice110',
'#165 controle: remember segue restaurando fora do login')
c2 =app .test_client ();c2 .set_cookie ('capybara_remember',alice .get_cookie ('capybara_remember').value )
r =post (c2 ,'/register',{'username':'alice110','password':PASSWORD })
check (r .status_code ==409 and not any (x .startswith ('session=')and 'session=;'not in x 
for x in r .headers .getlist ('Set-Cookie')),
'#165 cadastro duplicado: 409 sem sessão restaurada')

# --- #167 prefixos de API únicos -----------------------------------------
for path in ['/missions/claim','/account/password','/profile/settings','/auth/me']:
    limiter ._requests .clear ();r =app .test_client ().put (path )
    check (r .status_code ==405 and r .is_json ,f'#167 PUT {path } devolve JSON ({r .status_code })')
check ('API_PATH_PREFIXES'in read ('xadrez.py'),'#167 lista única de prefixos')

# --- #168 request_id no log + path sanitizado (estrutural) ---------------
xz =read ('xadrez.py')
# Beta 135 (500#79): linha so com tipo + request_id + path sanitizado,
# sem str(e) cru (PII/quebra de linha); stack segue no exc_info.
check ('Internal error [%s] on %s: %s'in xz and 'safe_path'in xz 
and 'request_id,\n                     safe_path, type(e).__name__, exc_info=True'in xz 
and 'Unhandled exception [%s] on %s: %s'in xz ,
'#168 request_id do 500 vai ao log, path sanitizado')

# --- #155 inventory lista + achievements explícito ------------------------
bob =reg ('bob110')
with get_db ()as conn :
    for i in range (105 ):
        conn .execute ("INSERT INTO achievements (username, seal, earned_at) VALUES ('bob110', ?, ?)",
        (f'selo{i :03d}',f'2026-01-01 00:{i //60 :02d}:{i %60 :02d}'))
    conn .execute ("UPDATE users SET inventory = ? WHERE username = 'bob110'",
    (json .dumps (['frame_bronze',42 ,None ]),))
me =get (bob ,'/auth/me').get_json ()
check (me ['inventory']==['frame_bronze'],'#155 inventory é lista de textos (lixo fora)')
check (len (me ['achievements'])==100 and me ['achievements'][-1 ]=='selo104'
and me ['achievements_total']==105 and me ['achievements_truncated']is True ,
'#155 selos: 100 mais recentes, total e truncamento explícitos')
with get_db ()as conn :
    conn .execute ("UPDATE users SET inventory = 'nao-json' WHERE username = 'bob110'")
check (get (bob ,'/auth/me').get_json ()['inventory']==[],'#155 inventory corrompido vira []')

# --- senha legada troca ----------------------------------------------------
carol =reg ('carol110')
with get_db ()as conn :
    conn .execute ("UPDATE users SET password = 'Legada!123' WHERE username = 'carol110'")
r =post (carol ,'/account/password',{'current_password':'Errada!123','new_password':'Nova!9876'})
check (r .status_code ==403 ,'legada: senha atual errada segue 403')
r =post (carol ,'/account/password',{'current_password':'Legada!123','new_password':'Nova!9876'})
stored =sql ("SELECT password FROM users WHERE username = 'carol110'")[0 ]['password']
check (r .status_code ==200 and stored .startswith (('pbkdf2:','scrypt:')),
'legada: troca com a senha certa e grava hash')

# --- username/google_sub em BLOB -------------------------------------------
dave =reg ('dave110')
with get_db ()as conn :
    conn .execute ("UPDATE users SET username = ? WHERE username = 'dave110'",(b'dave110',))
c3 =app .test_client ()
r =post (c3 ,'/login',{'username':'dave110','password':PASSWORD })
check (r .status_code ==200 and r .get_json ()['username']=='dave110',
'BLOB: login com username em BLOB entra e a sessão é texto')
check (get (c3 ,'/auth/me').status_code ==200 ,'BLOB: /auth/me depois do login')
erin =reg ('erin110')
with get_db ()as conn :
    conn .execute ("UPDATE users SET google_sub = ?, country_code = '' WHERE username = 'erin110'",(b'sub-erin',))
limiter ._requests .clear ()
r =erin .post ('/auth/country/detect',headers ={'Accept-Language':'pt-BR'})
check (r .status_code ==200 and r .get_json ().get ('country_code')=='BR',
'BLOB: detect_country com google_sub em BLOB')

# --- #161 auth_me limpa cookie persistente ---------------------------------
with app .test_request_context ('/auth/me'):
    from flask import session 
    session ['username']='fantasma110'
    resp ,code =A .auth_me ()
    check (code ==401 and 'capybara_remember=;'in (resp .headers .get ('Set-Cookie')or ''),
    '#161 auth_me sem conta apaga o cookie persistente')

    # --- #164 cobertura PUBLIC/OWNER -------------------------------------------
eps ={rule .endpoint for rule in app .url_map .iter_rules ()}
check (all (e in eps for e in xadrez .PUBLIC_ENDPOINTS ),'#164 PUBLIC_ENDPOINTS sem entrada morta')
check (all (k [0 ]in eps for k in xadrez .OWNER_FIELDS ),'#164 OWNER_FIELDS sem entrada morta')

# --- #151/#156 estrutural + não-texto ---------------------------------------
auth_src =read ('blueprints','auth.py')
# Ciclo 4 (b): SELECT do login com campos de banimento, enxuto e intencional.
check ('SELECT id, username, password, is_banned, ban_reason, ban_expires_at FROM users WHERE CAST(username AS TEXT) = ?'in auth_src ,'#156 SELECT do login enxuto (+banimento)')
c4 =app .test_client ()
r =post (c4 ,'/register',{'username':['x110'],'password':PASSWORD })
check (r .status_code ==400 and not sql ("SELECT 1 FROM users WHERE username LIKE '%x110%'"),
'#151 cadastro não-texto recusado sem gravar repr')
r =post (c4 ,'/login',{'username':'alice110','password':['x']})
check (r .status_code ==401 ,'#151 login não-texto é 401')

# controle: fluxo normal intacto
frank =reg ('frank110')
check (get (frank ,'/auth/me').status_code ==200 ,'controle: cadastro + /auth/me')
r =post (frank ,'/logout',{})
check (r .status_code ==200 and get (frank ,'/auth/me').status_code ==401 ,'controle: logout encerra')

print ('FALHAS:',errors if errors else 'nenhuma')
sys .exit (1 if errors else 0 )
