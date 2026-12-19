"""Beta 70: desafios diretos/de clube sem varredura a cada poll e GETs sem teto.

Bugs reproduzidos antes da correção:

1. ``GET /challenges/direct`` (poll de 8 s do cliente) fazia um UPDATE
   global de expiração em TODA chamada e não tinha ``@rate_limit``:
   130 chamadas seguidas respondiam 200, cada uma serializando escrita.
   Correção: varredura no máximo 1x/min no processo (padrão da Beta 47),
   filtro de 2 minutos direto no SELECT de entrada (mesma janela do
   /respond) e teto de 120/min.

2. ``POST /clubs/<id>/challenge`` não tinha trava, dedup nem expiração:
   o mesmo membro criava quantos desafios abertos quisesse (dois POSTs =
   duas linhas 'open'), enchendo a lista do clube. E o detalhe do clube
   mostrava desafios com mais de 1 dia como abertos, embora o aceite os
   expirasse. Correção: BEGIN IMMEDIATE + expiração dos velhos do clube +
   409 se o criador já tem desafio aberto; detalhe filtra a janela de 1 dia.

3. GETs restantes sem rate limit (/friends, /friends/active_games,
   /clubs/list, /clubs/<id>, /classic/ranking, /missions, /shop/catalog,
   /auth/me, /auth/config): martelar não recebia 429 nunca. Agora têm
   tetos folgados acima do poll real do cliente (15 s = 4/min).

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta70.db python3 tests/test_beta70_audit.py
"""
import os 
import sys 
import time 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
import blueprints .social as social # noqa: E402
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
PASSWORD ='Capy!9876'# Beta 99: fora da blocklist de senhas comuns


def read (*parts ):
    return open (os .path .join (BASE_DIR ,*parts ),encoding ='utf-8').read ()


def check (condition ,label ):
    print (('ok   'if condition else 'FALHA'),label )
    if not condition :
        errors .append (label )


def client ():
    limiter ._requests .clear ()
    return app .test_client ()


alice =client ()
bob =client ()
check (alice .post ('/register',json ={'username':'alice70','password':PASSWORD }).status_code ==200 ,'registra alice70')
check (bob .post ('/register',json ={'username':'bob70','password':PASSWORD }).status_code ==200 ,'registra bob70')
with get_db ()as conn :
    conn .execute ("UPDATE users SET google_sub = 'g70a', coins = 5000 WHERE username = 'alice70'")
    conn .execute ("UPDATE users SET google_sub = 'g70b' WHERE username = 'bob70'")

limiter ._requests .clear ()
club =alice .post ('/clubs/create',json ={'name':'Clube Beta70','description':'x','badge_id':1 ,'privacy':'public'})
check (club .status_code ==200 ,'alice funda o clube')
club_id =club .get_json ()['club_id']
check (bob .post ('/clubs/join',json ={'club_id':club_id }).status_code ==200 ,'bob entra no clube')

# --- 1. Desafio de clube duplicado --------------------------------------
limiter ._requests .clear ()
first =alice .post (f'/clubs/{club_id }/challenge',json ={'time_control':'180,2','mode':'blitz'})
check (first .status_code ==200 and first .get_json ().get ('success'),'primeiro desafio de clube criado')
first_id =first .get_json ()['challenge_id']
dup =alice .post (f'/clubs/{club_id }/challenge',json ={'time_control':'180,2','mode':'blitz'})
check (dup .status_code ==409 and dup .get_json ().get ('challenge_id')==first_id ,
f'segundo desafio aberto do mesmo criador recebe 409 com o id existente (veio {dup .status_code })')
with get_db ()as conn :
    open_count =conn .execute (
    "SELECT COUNT(*) AS n FROM club_challenges WHERE club_id = ? AND creator = 'alice70' AND status = 'open'",
    (club_id ,)).fetchone ()['n']
check (open_count ==1 ,'só um desafio aberto da alice no clube')

cancel =alice .post (f'/clubs/{club_id }/cancel_challenge',json ={'challenge_id':first_id })
check (cancel .status_code ==200 ,'alice cancela o desafio aberto')
again =alice .post (f'/clubs/{club_id }/challenge',json ={'time_control':'180,2','mode':'blitz'})
check (again .status_code ==200 ,'depois de cancelar, criar de novo funciona')

# --- 2. Desafio vencido não aparece no detalhe ---------------------------
with get_db ()as conn :
    conn .execute (
    "INSERT INTO club_challenges (club_id, creator, time_control, mode, status, created_at) "
    "VALUES (?, 'bob70', '180,2', 'blitz', 'open', datetime('now', '-2 days'))",(club_id ,))
limiter ._requests .clear ()
detail =bob .get (f'/clubs/{club_id }').get_json ()
check (all (c ['creator']!='bob70'for c in detail ['challenges']),
'detalhe do clube não mostra o desafio vencido de 2 dias')

# --- 3. Desafio direto vencido some mesmo com a varredura throttled -------
with get_db ()as conn :
    conn .execute (
    "INSERT INTO direct_challenges (sender, recipient, time_control, status, created_at) "
    "VALUES ('alice70', 'bob70', '180,2', 'pending', datetime('now', '-31 minutes'))")# Beta 298: TTL 30 min
    conn .execute (
    "INSERT INTO direct_challenges (sender, recipient, time_control, status, created_at) "
    "VALUES ('alice70', 'bob70', '600,0', 'pending', datetime('now'))")
    # Força a janela de throttle: a próxima consulta NÃO roda a varredura.
social ._last_direct_challenge_sweep =time .time ()
limiter ._requests .clear ()
listing =bob .get ('/challenges/direct').get_json ()
incoming_tcs =[c ['time_control']for c in listing ['incoming']]
check ('600,0'in incoming_tcs and '180,2'not in incoming_tcs ,
f'entrada mostra só o convite novo, não o vencido (veio {incoming_tcs })')

# --- 4. Tetos nos GETs que não tinham ------------------------------------
limiter ._requests .clear ()
codes =[bob .get ('/friends/active_games').status_code for _ in range (65 )]
check (429 in codes ,'GET /friends/active_games passa a responder 429 após o teto')

limiter ._requests .clear ()
codes =[bob .get ('/challenges/direct').status_code for _ in range (125 )]
check (429 in codes ,'GET /challenges/direct passa a responder 429 após o teto')

limiter ._requests .clear ()
codes =[bob .get ('/classic/ranking').status_code for _ in range (65 )]
check (429 in codes ,'GET /classic/ranking passa a responder 429 após o teto')

# --- 5. Guardas estruturais ----------------------------------------------
social_src =read ('blueprints','social.py')
check ('_last_direct_challenge_sweep'in social_src and 
"CAST(c.created_at AS TEXT) BETWEEN datetime('now', '-{DIRECT_CHALLENGE_TTL_MINUTES} minutes') AND datetime('now', '+{DIRECT_CHALLENGE_FUTURE_TOLERANCE_SECONDS} seconds')"in social_src ,# Beta 121: janela bilateral; Beta 169: constantes
'varredura de diretos throttled + filtro de 2 min no SELECT')
challenge_body =social_src .split ("def clubs_challenge")[1 ].split ("def clubs_accept_challenge")[0 ]
check ('BEGIN IMMEDIATE'in challenge_body and "CAST(status AS TEXT) = 'open'"in challenge_body and '409'in challenge_body ,
'criação de desafio de clube serializada com dedup e 409')
check ("CAST(created_at AS TEXT) BETWEEN datetime('now', '-1 day') AND datetime('now', '+1 day')"in social_src .split ('def clubs_detail')[1 ].split ('def clubs_respond')[0 ],
'detalhe do clube filtra desafios fora da janela de 1 dia')
for route in ['/friends','/friends/active_games','/clubs/list']:
    check (f"@social_bp.route('{route }', methods=['GET'])\n"in social_src and 
    'rate_limit'in social_src .split (f"route('{route }'")[1 ].split ('def ')[0 ],
    f'GET {route } tem rate limit')
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')

print ()
if errors :
    print (f'{len (errors )} FALHA(S):',errors )
    sys .exit (1 )
print ('Beta 70: todas as verificações passaram.')
