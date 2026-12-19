"""Beta 91: resíduos da família de saneamento das Betas 80-90.

1. `_current_game_is_restored` usava `row['restored'] or row['assisted']`
   crus: BLOB/texto '0' é truthy em Python e partida normal perdia
   moedas/missões/selo em silêncio. Agora `_safe_int` nos dois flags.
2. A contagem de vitórias do selo comparava `COALESCE(restored, 0) = 0`
   cru: BLOB '0' nunca casava e a vitória não contava. CAST nos dois.
3. `is_user_admin` comparava `row['is_admin'] == 1` cru: com is_admin em
   texto/BLOB '1' o /auth/me dizia admin (via _safe_number) e a porta
   negava. Agora a mesma conversão do payload.
4. O poll da fila ranqueada (`rematch_waiting_player`) usava
   `q.rating BETWEEN ? AND ?` e `ABS(q.rating - ?)` crus: rating em
   texto na fila nunca casava o BETWEEN e o pareamento travava. CAST
   em rating/min/max + parâmetros saneados.
5. `ORDER BY COALESCE(recruiting_open, 0)` dos recomendados: texto
   'abc' ordena acima do inteiro 1 no SQLite — clube fechado abria a
   lista. CAST (o payload já saneava desde a Beta 90).
6. `badge_id` cru vazava texto/BLOB nos payloads de clubes (lista,
   detalhe, guerra e ranking). `_safe_int(..., 1)` nos quatro pontos.
7. Detalhe do clube: `last_seen_at` em BLOB derrubava com HTTP 500
   (`bytes >= str`) e vazaria bytes no JSON. Só texto conta como
   online/válido; o resto vira offline/None.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta93.db python3 tests/test_beta93_audit.py
"""
import os 
import sqlite3 
import sys 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
from core .db import get_db # noqa: E402
from core .security import limiter # noqa: E402
from blueprints .game import _current_game_is_restored ,award_bot_seal_if_earned # noqa: E402
from blueprints .auth import is_user_admin # noqa: E402
from flask import request # noqa: E402
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

BASE_DIR =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
app =_install_csrf_client (xadrez .app )
errors =[]
PASSWORD ='Audit91#senha1'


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


def find_member (payload ,username ):
    """Acha o dict do membro (com 'online') em qualquer nível do payload."""
    if isinstance (payload ,dict ):
        if payload .get ('username')==username and 'online'in payload :
            return payload 
        for value in payload .values ():
            found =find_member (value ,username )
            if found is not None :
                return found 
    elif isinstance (payload ,list ):
        for item in payload :
            found =find_member (item ,username )
            if found is not None :
                return found 
    return None 


html =read ('templates','index.html','index.html')
game_py =read ('blueprints','game.py')
auth_py =read ('blueprints','auth.py')
social_py =read ('blueprints','social.py')

# --- Versão (atualizada na Beta 91) -----------------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'?v={ASSET_V}'in html and '?v=beta90'not in html ,f'assets ?v={ASSET_V}')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v93')
check (f'?v={ASSET_V}'in read ('static','sw.js'),'precache do SW em beta93')

a =client ();register (a ,'audit91a')
b =client ();register (b ,'audit91b')

# --- 1. restored/assisted em BLOB '0' não suprimem recompensas --------------
with get_db ()as conn :
    conn .execute (
    "INSERT INTO games (id, creator_user, white_user, black_user, game_type, status, restored, assisted) "
    "VALUES ('g91rest0','audit91a','audit91a','Bot:1','bot','active',?,0)",(sqlite3 .Binary (b'0'),))
    conn .execute (
    "INSERT INTO games (id, creator_user, white_user, black_user, game_type, status, restored, assisted) "
    "VALUES ('g91rest1','audit91a','audit91a','Bot:1','bot','active',?,0)",(sqlite3 .Binary (b'1'),))
    with app .test_request_context ('/game/g91rest0/state',method ='GET'):
        request .view_args ={'game_id':'g91rest0'}
        is_rest0 =_current_game_is_restored (conn )
    with app .test_request_context ('/game/g91rest1/state',method ='GET'):
        request .view_args ={'game_id':'g91rest1'}
        is_rest1 =_current_game_is_restored (conn )
check (is_rest0 is False ,'backend: restored BLOB 0 não conta como restaurada')
check (is_rest1 is True ,'backend: restored BLOB 1 continua restaurada')
check ("(row['restored'] or row['assisted'])"not in game_py ,'estrutural: sem flags cruas no restored')

# --- 2. Vitórias com restored BLOB contam para o selo -----------------------
with get_db ()as conn :
    for i in range (3 ):
        conn .execute (
        "INSERT INTO games (id, creator_user, white_user, black_user, game_type, status, winner, bot_seal, restored, assisted, history, fen, turn) "
        "VALUES (?,?,?,?, 'bot','finished','white','C',?,0,'[{\"uci\": \"e2e4\"}, {\"uci\": \"e7e5\"}, {\"uci\": \"g1f3\"}, {\"uci\": \"b8c6\"}, {\"uci\": \"f1b5\"}, {\"uci\": \"a7a6\"}, {\"uci\": \"b5a4\"}, {\"uci\": \"g8f6\"}, {\"uci\": \"e1g1\"}, {\"uci\": \"f8e7\"}]', 'r1bqk2r/1pppbppp/p1n2n2/4p3/B3P3/5N2/PPPP1PPP/RNBQ1RK1 w kq - 4 6', 'w')",# Beta 135: replay legal
        (f'g91seal{i }','audit91a','audit91a','Bot:1',sqlite3 .Binary (b'0')))
        # Beta 289 final (500#127): maximo 2 contadas/dia; uma e de ontem.
    conn .execute ("UPDATE games SET updated_at = datetime('now', '-1 day') WHERE id = 'g91seal0'")
    got_seal =award_bot_seal_if_earned (conn ,'audit91a','C')
    # restored=1 de verdade continua fora da contagem (selo P não sai)
    for i in range (3 ):
        conn .execute (
        "INSERT INTO games (id, creator_user, white_user, black_user, game_type, status, winner, bot_seal, restored, assisted, history, fen, turn) "
        "VALUES (?,?,?,?, 'bot','finished','white','P',1,0,'[{\"uci\": \"e2e4\"}, {\"uci\": \"e7e5\"}, {\"uci\": \"g1f3\"}, {\"uci\": \"b8c6\"}, {\"uci\": \"f1b5\"}, {\"uci\": \"a7a6\"}, {\"uci\": \"b5a4\"}, {\"uci\": \"g8f6\"}, {\"uci\": \"e1g1\"}, {\"uci\": \"f8e7\"}]', 'r1bqk2r/1pppbppp/p1n2n2/4p3/B3P3/5N2/PPPP1PPP/RNBQ1RK1 w kq - 4 6', 'w')",
        (f'g91sealp{i }','audit91a','audit91a','Bot:1'))
    got_p =award_bot_seal_if_earned (conn ,'audit91a','P')
check (got_seal is True ,'backend: 3 vitórias com restored BLOB valem o selo')
check (got_p is False ,'backend: vitórias restauradas (1) seguem fora da contagem')
check ('CAST(restored AS INTEGER)'in game_py and 'CAST(assisted AS INTEGER)'in game_py ,
'estrutural: contagem do selo com CAST')

# --- 3. is_admin em texto/BLOB: porta e payload concordam -------------------
with get_db ()as conn :
    conn .execute ("UPDATE users SET is_admin = ? WHERE username = 'audit91b'",(sqlite3 .Binary (b'1'),))
    admin_fn =is_user_admin ('audit91b',conn )
r =b .get ('/auth/me');me_b =r .get_json ()or {}
check (admin_fn is True and me_b .get ('is_admin')is True ,
'backend: is_admin BLOB 1 é admin na porta e no payload')
with get_db ()as conn :
    conn .execute ("UPDATE users SET is_admin = 0 WHERE username = 'audit91b'")
    admin_fn0 =is_user_admin ('audit91b',conn )
r =b .get ('/auth/me');me_b0 =r .get_json ()or {}
check (admin_fn0 is False and me_b0 .get ('is_admin')is False ,
'backend: is_admin 0 segue não-admin nos dois')
check ("row['is_admin'] == 1"not in auth_py ,'estrutural: sem comparação crua de is_admin')

# --- 4. Fila ranqueada: rating em texto não trava o pareamento --------------
with get_db ()as conn :
    for u in ('audit91a','audit91b'):
        conn .execute ("UPDATE users SET google_sub = ?, google_email = ?, calibrated = 1, rating = 400 WHERE username = ?",
        (f'sub-{u }',f'{u }@example.com',u ))
limiter ._requests .clear ()
rj =a .post ('/matchmaking/ranked/join',json ={})
check (rj .status_code ==200 and rj .get_json ().get ('status')=='queued','backend: join ranqueado enfileira')
with get_db ()as conn :
    conn .execute ("DELETE FROM ranked_queue")
    conn .execute ("INSERT INTO ranked_queue (username, rating, min_rating, max_rating, time_control, status, queued_at, heartbeat_at) "
    "VALUES ('audit91a',400,0,2147483647,'180,2','waiting',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)")
    conn .execute ("INSERT INTO ranked_queue (username, rating, min_rating, max_rating, time_control, status, queued_at, heartbeat_at) "
    "VALUES ('audit91b','abc',0,2147483647,'180,2','waiting',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)")
    conn .execute ("INSERT INTO user_presence (username, last_seen_at) VALUES ('audit91b', CURRENT_TIMESTAMP) "
    "ON CONFLICT(username) DO UPDATE SET last_seen_at = CURRENT_TIMESTAMP")
rs =a .get ('/matchmaking/ranked/status');status_data =rs .get_json ()or {}
check (rs .status_code ==200 and status_data .get ('status')=='matched'and status_data .get ('game_id'),
'backend: poll pareia mesmo com rating em texto na fila')
check ('CAST(rating AS INTEGER) BETWEEN'in game_py ,'estrutural: pareamento com CAST no rating da fila (Ciclo 5: fila cruzada)')

# --- 5/6/7. Clubes: ordem dos recomendados, badge_id e presença ------------
with get_db ()as conn :
    conn .execute ("INSERT INTO clubs (id, name, leader, recruiting_open, member_count, badge_id) VALUES (9101,'Closed91','audit91a','abc',5,'xyz')")
    conn .execute ("INSERT INTO clubs (id, name, leader, recruiting_open, member_count, badge_id) VALUES (9102,'Open91','audit91a',1,1,3)")
    conn .execute ("INSERT OR IGNORE INTO club_members (club_id, username, role) VALUES (9102,'audit91a','leader')")
limiter ._requests .clear ()
r =a .get ('/clubs/list?sort=recommended');lst =r .get_json ()or {}
names =[c .get ('name')for c in lst .get ('clubs',[])]
check (r .status_code ==200 and names [:2 ]==['Open91','Closed91'],
'backend: recomendados põem o clube aberto antes do fechado com texto')
badges_list ={c .get ('name'):c .get ('badge_id')for c in lst .get ('clubs',[])}
check (badges_list .get ('Closed91')==1 and badges_list .get ('Open91')==3 ,
'backend: badge_id em texto vira inteiro na lista')

r =a .get ('/clubs/ranking');rank =r .get_json ()or {}
badges_rank ={c .get ('name'):c .get ('badge_id')for c in rank .get ('clubs',[])}
check (r .status_code ==200 and badges_rank .get ('Closed91')==1 ,
'backend: badge_id em texto vira inteiro no ranking')

r =a .get ('/clubs/9101');detail =r .get_json ()or {}
check (r .status_code ==200 and (detail .get ('club')or {}).get ('badge_id')==1 ,
'backend: badge_id em texto vira inteiro no detalhe')

with get_db ()as conn :
    conn .execute ("INSERT INTO user_presence (username, last_seen_at) VALUES ('audit91a', ?) "
    "ON CONFLICT(username) DO UPDATE SET last_seen_at = excluded.last_seen_at",
    (sqlite3 .Binary (b'2026-01-01 00:00:00'),))
r =a .get ('/clubs/9102');detail2 =r .get_json ()or {}
member =find_member (detail2 ,'audit91a')
check (r .status_code ==200 ,'backend: detalhe do clube não derruba com last_seen em BLOB')
check (member is not None and member .get ('online')is False and member .get ('last_seen_at')is None ,
'backend: presença em BLOB vira offline sem vazar bytes')
check ('CAST(recruiting_open AS INTEGER)'in social_py ,'estrutural: recomendados com CAST')
check ("isinstance(r['last_seen_at'], str)"in social_py ,'estrutural: presença só aceita texto')

if errors :
    print (f'\nFALHOU: {len (errors )} check(s)')
    sys .exit (1 )
print ('\nOK: todos os checks da Beta 91 passaram')
