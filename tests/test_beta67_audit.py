"""Beta 67: rotação do remember-me sem janela de graça deslogava o jogador.

Contexto: ao restaurar a sessão pelo token persistente, o servidor revogava
o token antigo na hora (``revoke_remember_token``) e emitia um novo no
``Set-Cookie`` da resposta. Duas requisições simultâneas com o cookie antigo
(página + poll ao reabrir o app, duas abas) faziam a segunda falhar na
autenticação e ainda receber ``clear_remember_cookie`` — a resposta que
chegasse por último apagava o cookie bom no navegador e o jogador era
deslogado sem ter clicado em sair.

Correção: a rotação encurta a validade do token antigo para uma graça de
60 s (``rotate_remember_token``) em vez de apagá-lo; logout e sessão
inválida continuam revogando na hora.

1. Restauração normal pelo token antigo (200) e pelo token novo (200).
2. Requisição concorrente com o token antigo logo após a rotação: antes
   401 + cookie apagado; depois 200 (graça).
3. Depois que a graça expira no banco, o token antigo volta a dar 401.
4. Logout continua revogando o token na hora (401 imediato).
5. Guardas estruturais: a restauração usa a rotação com graça; o logout
   usa a revogação imediata.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta68.db python3 tests/test_beta68_audit.py
"""
import os 
import sys 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
from _csrf_client import install as _install_csrf_client 
from core .auth_sessions import _hash 
from core .db import get_db # noqa: E402
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

app =_install_csrf_client (xadrez .app )
errors =[]
PASSWORD ='senha-teste-67!'


def check (condition ,label ):
    print (('ok   'if condition else 'FALHA'),label )
    if not condition :
        errors .append (label )


def read (*parts ):
    with open (os .path .join (os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))),*parts ),encoding ='utf-8')as fh :
        return fh .read ()


def remember_token_of (response ):
    for cookie in response .headers .getlist ('Set-Cookie'):
        if cookie .startswith ('capybara_remember='):
            value =cookie .split (';',1 )[0 ].split ('=',1 )[1 ]
            return value or None 
    return None 


def client_with_token (token ):
    client =app .test_client ()
    client .set_cookie ('capybara_remember',token )
    return client 


    # --- Cadastro e token inicial -------------------------------------------
alice =app .test_client ()
reg =alice .post ('/register',json ={'username':'grace_alice','password':PASSWORD })
check (reg .status_code ==200 ,'registra grace_alice')
token1 =remember_token_of (reg )
check (bool (token1 ),'cadastro emite o token remember-me inicial')

# --- 1. Restauração normal: token antigo emite um novo ------------------
restore1 =client_with_token (token1 )
me1 =restore1 .get ('/auth/me')
check (me1 .status_code ==200 and me1 .get_json ().get ('username')=='grace_alice',
'restauração pelo token antigo funciona')
token2 =remember_token_of (me1 )
check (bool (token2 )and token2 !=token1 ,'a restauração rotaciona para um token novo')

# --- 2. Concorrente com o token antigo logo após a rotação (graça) -------
concurrent =client_with_token (token1 )
me2 =concurrent .get ('/auth/me')
check (me2 .status_code ==200 and me2 .get_json ().get ('username')=='grace_alice',
'requisição concorrente com o token antigo ainda restaura na graça')

fresh =client_with_token (token2 )
me3 =fresh .get ('/auth/me')
check (me3 .status_code ==200 ,'o token novo também restaura')

# --- 3. Graça expirada no banco: o token antigo volta a dar 401 ----------
with get_db ()as conn :
    conn .execute ("UPDATE auth_sessions SET expires_at = '2000-01-01 00:00:00' WHERE token_hash = ?",(_hash (token1 ),))
expired =client_with_token (token1 )
check (expired .get ('/auth/me').status_code ==401 ,'token antigo expirado não restaura mais')

# --- 4. Logout revoga na hora --------------------------------------------
carol =app .test_client ()
reg_c =carol .post ('/register',json ={'username':'grace_carol','password':PASSWORD })
token_c =remember_token_of (reg_c )
check (carol .post ('/logout',json ={}).status_code ==200 ,'logout de grace_carol')
after_logout =client_with_token (token_c )
check (after_logout .get ('/auth/me').status_code ==401 ,'logout revoga o token na hora, sem graça')

# --- 5. Guardas estruturais ----------------------------------------------
sessions_src =read ('core','auth_sessions.py')
xadrez_src =read ('xadrez.py')
auth_src =read ('blueprints','auth.py')
check ('def rotate_remember_token'in sessions_src ,'rotate_remember_token existe')
check ('rotate_remember_token(remember_token)'in xadrez_src ,'restauração usa a rotação com graça')
check ('revoke_remember_token(remember_cookie_from_request()'in auth_src ,'logout segue com revogação imediata (Beta 143: le nome novo e antigo)')
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')

print ()
if errors :
    print (f'{len (errors )} FALHA(S):')
    for label in errors :
        print (' -',label )
    sys .exit (1 )
print ('test_beta68_audit ok')
