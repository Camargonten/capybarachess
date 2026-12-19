"""Beta 66: promo unlock_all gravava saldo/inventário absolutos da leitura.

Contexto: no SQLite tudo serializa (BEGIN IMMEDIATE), mas no PostgreSQL
(READ COMMITTED) o ``/redeem_promo`` usa a trava global enquanto a compra
(``/purchase``) e o aceite de presente usam a trava por escopo
``user:{username}`` — as duas não se serializam entre si (mesma classe da
Beta 64, que corrigiu o ramo de moedas do promo mas deixou o ramo
``unlock_all``). Antes, o ramo ``unlock_all`` gravava
``inventory = <união da leitura>`` e ``coins = set_coins`` absolutos: uma
compra concorrente entre a leitura e a escrita era apagada — o item pago
sumia do inventário e o débito voltava (compra de graça).

1. Sequência antiga reproduzida em SQL puro (compra entre leitura e
   escrita absoluta -> item some, débito apagado).
2. Fluxo HTTP normal do ``unlock_all``: inventário completo e saldo final.
3. Compra concorrente injetada entre a leitura e a escrita (proxy sobre a
   conexão): a guarda ``coins = ? AND inventory = ?`` falha, o endpoint
   relê a linha, preserva o item pago e a variação de saldo sobre o
   ``set_coins`` (2000 + (400 - 500) = 1900).
4. Guardas estruturais no ramo ``unlock_all``.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta66.db python3 tests/test_beta66_audit.py
"""
import os 
import sys 
from contextlib import contextmanager 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
import blueprints .user as user_module # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
from core .constants import PROMO_CODES # noqa: E402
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
PASSWORD ='senha-beta66!'

PROMO_CODES ['testebeta66']={
'type':'unlock_all',
'set_coins':2000 ,
'description':'teste beta66',
}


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
    return c 


def user_row (username ):
    with get_db ()as conn :
        return conn .execute (
        "SELECT coins, inventory FROM users WHERE username = ?",(username ,)
        ).fetchone ()


        # --- A: sequência antiga (lost update) --------------------------------------
with get_db ()as conn :
    conn .execute ("INSERT OR IGNORE INTO users (username, password, coins, rating) "
    "VALUES ('velho66', 'x', 500, 400)")
    conn .execute ("UPDATE users SET inventory = '[]' WHERE username = 'velho66'")
    conn .execute ("UPDATE users SET coins = coins - 100, inventory = '[\"item_pago\"]' "
    "WHERE username = 'velho66'")
    conn .execute ("UPDATE users SET inventory = '[\"tudo\"]', coins = 2000 "
    "WHERE username = 'velho66'")
    row =conn .execute ("SELECT coins, inventory FROM users WHERE username = 'velho66'").fetchone ()
check ('item_pago'not in row ['inventory']and row ['coins']==2000 ,
'sequência antiga apaga a compra concorrente (bug reproduzido)')

# --- B: fluxo HTTP normal -----------------------------------------------------
c =register (client (),'promo66')
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins = 500, inventory = '[]' WHERE username = 'promo66'")
r =c .post ('/redeem_promo',json ={'code':'testebeta66'})
check (r .status_code ==200 and r .get_json ().get ('success')is True ,
'redeem unlock_all responde sucesso')
row =user_row ('promo66')
import json as _json 
inv =set (_json .loads (row ['inventory']or '[]'))
from core .constants import SHOP_ITEMS ,MISSION_ITEMS 
check (set (SHOP_ITEMS )<=inv and set (MISSION_ITEMS )<=inv ,
'inventário completo após unlock_all')
check (row ['coins']==2000 ,'saldo final = set_coins no fluxo normal')

# --- C: compra concorrente injetada entre leitura e escrita -------------------
c2 =register (client (),'promo66b')
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins = 500, inventory = '[]' WHERE username = 'promo66b'")

real_get_db =user_module .get_db 
injected ={'done':False }


class _ProxyConn :
    def __init__ (self ,conn ):
        self ._conn =conn 

    def execute (self ,sql ,params =()):
        if (not injected ['done']and isinstance (sql ,str )
        and sql .startswith ('UPDATE users SET inventory')):
            injected ['done']=True 
            # Compra concorrente (trava user:) no meio do promo (trava global):
            self ._conn .execute (
            "UPDATE users SET coins = coins - 100, inventory = '[\"item_pago\"]' "
            "WHERE username = 'promo66b'")
        return self ._conn .execute (sql ,params )

    def __getattr__ (self ,name ):
        return getattr (self ._conn ,name )


@contextmanager 
def proxy_get_db ():
    with real_get_db ()as conn :
        yield _ProxyConn (conn )


user_module .get_db =proxy_get_db 
try :
    r =c2 .post ('/redeem_promo',json ={'code':'testebeta66'})
finally :
    user_module .get_db =real_get_db 
check (injected ['done'],'injeção da compra concorrente aconteceu')
check (r .status_code ==200 and r .get_json ().get ('success')is True ,
'redeem com concorrência responde sucesso')
row =user_row ('promo66b')
inv =set (_json .loads (row ['inventory']or '[]'))
check ('item_pago'in inv ,'item pago concorrente preservado no inventário')
check (row ['coins']==1900 ,'débito concorrente preservado sobre o set_coins (2000-100)')

# --- D: guardas estruturais ---------------------------------------------------
user_py =read ('blueprints','user.py')
# Beta 82: guarda com COALESCE(coins, 0) (NULL = 0 nunca casava)
check ("WHERE CAST(username AS TEXT) = ? AND COALESCE(CAST(coins AS INTEGER), 0) = ? AND COALESCE(CAST(inventory AS TEXT), '') = COALESCE(?, '')"in user_py ,# Beta 92: CAST
'unlock_all grava guardado por coins + inventory lidos')
check ("UPDATE users SET inventory = ?, coins = ? WHERE username = ?\""not in user_py ,
'escrita absoluta antiga do unlock_all removida')

# --- E: versão beta66 ---------------------------------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'?v={ASSET_V}'in read ('static','sw.js'),'precache do SW em beta66')
check (f'?v={ASSET_V}'in read ('templates','index.html','index.html'),f'assets ?v={ASSET_V}')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'cache do SW v66')

print ()
if errors :
    print (f'{len (errors )} FALHA(s):')
    for e in errors :
        print (' -',e )
    sys .exit (1 )
print ('test_beta66_audit ok')
