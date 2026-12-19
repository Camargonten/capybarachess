"""Beta 82: saldo/contadores NULL (corrompidos) não podem perder prêmio
nem travar fluxo — a mesma classe das Betas 78–81, em pontos que ficaram.

Bugs reproduzidos antes da correção:

1. `award_game_coins` somava `coins = coins + ?` sem COALESCE: com
   `coins` NULL o prêmio sumia (NULL + valor = NULL), mas a linha em
   `game_coin_awards` já estava consumida — a idempotência impedia
   pagar de novo. O jogador perdia as moedas para sempre.
2. O prêmio em moedas do `/redeem_promo` tinha o mesmo problema
   (`coins + ?` e `promo_count + 1`): NULL engolia os dois, com a
   redemption já gravada (segunda tentativa: "já usado").
3. A guarda do `/redeem_promo` unlock_all comparava `coins = ?` com o
   valor saneado (NULL lido como 0): `NULL = 0` nunca casa, as 3
   tentativas falhavam e o código respondia 400 para sempre.
4. A troca de nome grátis (primeira troca, custo 0) falhava com
   `coins` NULL: a guarda `coins >= 0` vira NULL (falso) e a resposta
   era "São necessárias 100 moedas" para uma troca gratuita.
5. `auth_version` NULL nunca incrementava (`NULL + 1 = NULL`) na troca
   de senha, no logout-all e no reset: a validação lê NULL como 1
   (`_safe_int(..., 1) or 1`), então sessões antigas continuavam
   casando com a versão 1 — trocar a senha NÃO invalidava as outras
   sessões nesse estado corrompido.
6. `_normalize_history` fazia `float()` de inteiro gigante do JSON
   gravado sem capturar OverflowError (500 no /state e afins), e o
   `/game/restore` aceitava `white_time`/`black_time` gigantes do corpo
   estourando OverflowError fora do `except` (500 em vez de 400).

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta82.db python3 tests/test_beta82_audit.py
"""
import json 
import os 
import sys 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
import blueprints .game as game_mod # noqa: E402
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
from core import constants as user_mod # noqa: E402  # Beta 151: promos em core.constants
from _csrf_client import install as _install_csrf_client # noqa: E402
from core .db import get_db # noqa: E402
from core .security import limiter # noqa: E402

BASE_DIR =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
app =_install_csrf_client (xadrez .app )
errors =[]
PASSWORD ='senha-beta82'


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


def db_user (username ):
    with get_db ()as conn :
        return conn .execute (
        "SELECT coins, promo_count, auth_version, display_name, "
        "display_name_changes, inventory FROM users WHERE username = ?",
        (username ,)).fetchone ()


def set_user (username ,**fields ):
    assignments =', '.join (f'{k } = ?'for k in fields )
    with get_db ()as conn :
        conn .execute (f"UPDATE users SET {assignments } WHERE username = ?",
        (*fields .values (),username ))


        # --- A: prêmio de moedas de partida com saldo NULL -------------------------
ca =register (client (),'PremioNulo82')
set_user ('PremioNulo82',coins =None )
with get_db ()as conn :
# Beta 122: award exige partida existente (sem moeda fantasma).
    conn .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,status,fen,history,turn) "
    "VALUES ('beta82-game-a','PremioNulo82','Bot:1','PremioNulo82','bot','checkmate',"
    "'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1','[]','w')")
    paid =game_mod .award_game_coins (conn ,'beta82-game-a','PremioNulo82',5 )
    conn .commit ()
check (paid ==5 and db_user ('PremioNulo82')['coins']==5 ,
'award_game_coins paga sobre saldo NULL (COALESCE) sem perder o prêmio')
with get_db ()as conn :
    paid2 =game_mod .award_game_coins (conn ,'beta82-game-a','PremioNulo82',5 )
    conn .commit ()
check (paid2 ==0 and db_user ('PremioNulo82')['coins']==5 ,
'award_game_coins continua idempotente (não paga 2x)')

# --- B: troca de nome grátis com saldo NULL --------------------------------
cb =register (client (),'NomeNulo82')
set_user ('NomeNulo82',coins =None ,display_name_changes =0 )
r =cb .post ('/profile/name',json ={'display_name':'Nome Novo82'})
check (r .status_code ==200 and db_user ('NomeNulo82')['display_name']=='Nome Novo82',
f'troca de nome grátis funciona com coins NULL (HTTP {r .status_code })')
check (db_user ('NomeNulo82')['coins']==0 ,
'saldo NULL vira 0 após a troca grátis (sem inventar moedas)')
# Troca paga continua recusada sem saldo (NULL lido como 0 < 100).
set_user ('NomeNulo82',coins =None )
r =cb .post ('/profile/name',json ={'display_name':'Outro Nome82'})
check (r .status_code ==400 ,
f'troca paga com saldo NULL segue recusada (HTTP {r .status_code })')

# --- C: promo de moedas com saldo/contador NULL ----------------------------
cc =register (client (),'PromoNulo82')
set_user ('PromoNulo82',coins =None ,promo_count =None )
r =cc .post ('/redeem_promo',json ={'code':'capybara123'})
u =db_user ('PromoNulo82')
check (r .status_code ==200 and u ['coins']==100 and u ['promo_count']==1 ,
f'promo soma sobre coins/promo_count NULL (HTTP {r .status_code }, '
f'coins={u ["coins"]}, promo_count={u ["promo_count"]})')
r =cc .post ('/redeem_promo',json ={'code':'capybara123'})
check (r .status_code ==400 and db_user ('PromoNulo82')['coins']==100 ,
'segundo resgate do mesmo código segue recusado sem somar de novo')

# --- D: promo unlock_all com saldo NULL -------------------------------------
user_mod .PROMO_CODES ['admteste82']={
'type':'unlock_all','max_global_uses':1 ,'set_coins':2000 ,
'description':'teste beta82'}
cd =register (client (),'UnlockNulo82')
set_user ('UnlockNulo82',coins =None )
r =cd .post ('/redeem_promo',json ={'code':'admteste82'})
u =db_user ('UnlockNulo82')
owned =json .loads (u ['inventory']or '[]')
check (r .status_code ==200 and u ['coins']==2000 and 'frame_oak'in owned ,
f'unlock_all aplica com coins NULL (HTTP {r .status_code })')

# --- E: auth_version sobe de verdade no logout-all ---------------------------
# (a coluna é NOT NULL no schema atual, então o NULL aqui é só defesa em
# profundidade para banco legado — o incremento normal é o que vale.)
ce =register (client (),'SessaoNula82')
antes =db_user ('SessaoNula82')['auth_version']
r =ce .post ('/account/logout_all',json ={})
check (r .status_code ==200 and db_user ('SessaoNula82')['auth_version']==antes +1 ,
'logout_all incrementa auth_version (sessões antigas morrem)')

# --- F: histórico com relógio gigante não derruba a normalização -------------
try :
    normalized =game_mod ._normalize_history (
    json .dumps ([{'uci':'e2e4','white_time':10 **400 ,'black_time':30 }]))
    ok_norm =(len (normalized )==1 and normalized [0 ].get ('uci')=='e2e4'
    and 'white_time'not in normalized [0 ]
    and normalized [0 ].get ('black_time')==30.0 )
except (OverflowError ,ValueError ,TypeError ):
    ok_norm =False 
check (ok_norm ,'_normalize_history descarta relógio gigante sem OverflowError')

# --- G: restore com relógio gigante do cliente vira 400, não 500 -------------
cf =register (client (),'RestoreNulo82')
r =cf .post ('/game/restore',json ={
'history':['e2e4'],'bot_number':1 ,'color':'white',
'time_control':'180,2','white_time':10 **400 ,'black_time':180 })
check (r .status_code ==400 ,
f'restore com white_time gigante recusado com 400 (HTTP {r .status_code })')
r =cf .post ('/game/restore',json ={
'history':['e2e4'],'bot_number':1 ,'color':'white',
'time_control':'180,2','white_time':'abc','black_time':180 })
check (r .status_code ==400 ,
f'restore com white_time texto recusado com 400 (HTTP {r .status_code })')

# --- H: estruturais ------------------------------------------------------------
game_py =read ('blueprints','game.py')
check ("coins = CASE WHEN COALESCE(CAST(coins AS INTEGER), 0) > 2147483647 - ? THEN 2147483647 ELSE COALESCE(CAST(coins AS INTEGER), 0) + ? END"in game_py ,  # Ciclo 10: CAST+clamp int4
'award_game_coins usa COALESCE+CAST com clamp int4 (Ciclo 10)')
check ('except (TypeError, ValueError, OverflowError):  # Beta 82'in game_py 
or 'except (TypeError, ValueError, OverflowError):  # Beta 82:'in game_py ,
'_normalize_history captura OverflowError no float() do relógio')
check ("except (TypeError, ValueError, OverflowError):  # Beta 82: int gigante do corpo\n        return jsonify({\"error\": \"Relógios inválidos.\"}), 400"in game_py ,
'restore captura OverflowError dos relógios do corpo (400, não 500)')
user_py =read ('blueprints','user.py')
check ("coins = CASE WHEN COALESCE(CAST(coins AS INTEGER), 0) > 2147483647 - ? THEN 2147483647 ELSE COALESCE(CAST(coins AS INTEGER), 0) + ? END, promo_count = CASE WHEN COALESCE(CAST(promo_count AS INTEGER), 0) >= 2147483647 THEN 2147483647 ELSE COALESCE(CAST(promo_count AS INTEGER), 0) + 1 END"in user_py ,
'promo de moedas usa COALESCE em coins e promo_count (Ciclo 10: clamp int4)')
check ("COALESCE(CAST(coins AS INTEGER), 0) = ?"in user_py ,# Beta 92: CAST
'guarda do unlock_all compara COALESCE(coins, 0) com o valor lido')
check ("coins = COALESCE(CAST(coins AS INTEGER), 0) - ? WHERE CAST(username AS TEXT) = ? AND COALESCE(CAST(coins AS INTEGER), 0) >= ?"in user_py ,# Beta 92: CAST
'troca de nome debita/guarda com COALESCE')
check ("next_auth_version"in user_py ,# Beta 121: saneada+1 em Python
'reset sobe auth_version saneada')
auth_py =read ('blueprints','auth.py')
check (auth_py .count ("next_auth_version")>=2 ,# Beta 121
'troca de senha e logout-all sobem auth_version saneada')
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v82')
check (f'?v={ASSET_V}'in read ('static','sw.js'),'precache do SW em beta82')
check (f'?v={ASSET_V}'in read ('templates','index.html','index.html'),f'assets ?v={ASSET_V}')

print ()
if errors :
    print (f"{len (errors )} FALHA(s):")
    for label in errors :
        print (' -',label )
    sys .exit (1 )
print ('Beta 82: todas as verificações passaram.')
