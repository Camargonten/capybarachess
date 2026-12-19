"""Beta 92: resíduos da família de saneamento (CAST/guarda de sequência).

Backend:
1. `ranked_queue_join` sem CAST (a Beta 91 pôs só no poll): vaga com
   rating/min/max em texto/BLOB nunca casava no join e o pareamento travava.
2. Matchmake clássico: `rating BETWEEN` cru na consulta principal (a Beta 90
   castou só o fallback) — bot com rating em texto nunca era sorteável.
3. `revoke_unearned_seals` (boot) sem CAST: contava 0 vitórias com
   restored/assisted em BLOB '0' e apagava selo legítimo concedido na Beta 91.
4. Promo `unlock_all`: guarda `COALESCE(coins, 0) = ?` nunca casava com coins
   em texto/BLOB -> 400 eterno. CAST na guarda.
5. Guardas de débito (nome/compra) sem CAST: texto > inteiro casava a guarda
   em corrida e negativava o saldo. CAST nos dois lados.
6. Senha em BLOB: login, troca de senha e boot (migração de legadas)
   derrubavam com TypeError (500 / app não sobe). Decodifica para texto.
7. Textos do payload de `/auth/me` em BLOB derrubavam o jsonify (500).
   `_as_text` nos campos de texto.
8. `muted_until` em BLOB -> 500 ao postar; texto inválido ('abc') silenciava
   para sempre. Só timestamp ISO plausível conta como silêncio.
9. `password_hash` do clube em BLOB -> 500 no join em vez de 403.
10. `classic_mode` cru: partida amigável com texto '0' virava 'bermuda' no
    histórico do jogador. `_safe_int`.
11. Presença em BLOB sempre "online" nas consultas SQL (BLOB ordena acima de
    TEXT). CAST(... AS TEXT) nas comparações de last_seen_at.

Frontend:
12. POSTs de partida (timeout, empate, takeback, desistência, aborto)
    aplicavam a resposta sem conferir se ainda era a mesma partida.
13. Entradas em partida sem guarda de sequência; desafio aceito em partida
    era marcado como lançado e nunca abria; poll do link forçava a tela com
    o modal fechado; envio de amizade sem sequência; resgate/nome/bio sem
    trava de duplo envio; conquistas piscavam bloqueado e marcavam "visto"
    sem o usuário ver.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta93.db python3 tests/test_beta93_audit.py
"""
import os 
import sqlite3 
import sys 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
from core .db import get_db ,revoke_unearned_seals # noqa: E402
from core .security import limiter # noqa: E402
from core .constants import PROMO_CODES ,SHOP_ITEMS # noqa: E402
from werkzeug .security import generate_password_hash # noqa: E402

BASE_DIR =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
app =_install_csrf_client (xadrez .app )
errors =[]
PASSWORD ='Teste@92x'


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


def find_game_entry (payload ,game_id ):
    if isinstance (payload ,dict ):
        if payload .get ('game_id')==game_id :
            return payload 
        for value in payload .values ():
            found =find_game_entry (value ,game_id )
            if found is not None :
                return found 
    elif isinstance (payload ,list ):
        for item in payload :
            found =find_game_entry (item ,game_id )
            if found is not None :
                return found 
    return None 


html =read ('templates','index.html','index.html')
game_py =read ('blueprints','game.py')
user_py =read ('blueprints','user.py')
auth_py =read ('blueprints','auth.py')
social_py =read ('blueprints','social.py')
db_py =read ('core','db.py')

# --- Versão (atualizada na Beta 92) -----------------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'?v={ASSET_V}'in html and '?v=beta91'not in html ,f'assets ?v={ASSET_V}')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v93')
check (f'?v={ASSET_V}'in read ('static','sw.js'),'precache do SW em beta93')

a =client ();register (a ,'audit92a')
b =client ();register (b ,'audit92b')

# --- 1. Fila ranqueada: join pareia com vaga em texto/BLOB -------------------
with get_db ()as conn :
    for u in ('audit92a','audit92b'):
        conn .execute ("UPDATE users SET google_sub = ?, google_email = ?, calibrated = 1, rating = 400 WHERE username = ?",
        (f'sub-{u }',f'{u }@example.com',u ))
    conn .execute ("DELETE FROM ranked_queue")
    conn .execute ("INSERT INTO ranked_queue (username, rating, min_rating, max_rating, time_control, status, queued_at, heartbeat_at) "
    "VALUES ('audit92b',?,?,?,?, 'waiting',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)",
    (sqlite3 .Binary (b'400'),sqlite3 .Binary (b'0'),sqlite3 .Binary (b'2147483647'),'180,2'))
    conn .execute ("INSERT INTO user_presence (username, last_seen_at) VALUES ('audit92b', CURRENT_TIMESTAMP) "
    "ON CONFLICT(username) DO UPDATE SET last_seen_at = CURRENT_TIMESTAMP")
limiter ._requests .clear ()
rj =a .post ('/matchmaking/ranked/join',json ={})
join_data =rj .get_json ()or {}
check (rj .status_code ==200 and join_data .get ('status')=='matched'and join_data .get ('game_id'),
'backend: join ranqueado pareia com vaga em BLOB/texto')
check ('CAST(rating AS INTEGER) BETWEEN'in game_py and 'CAST(min_rating AS INTEGER)'in game_py ,  # Ciclo 5: fila cruzada
'estrutural: join da fila com CAST (como o poll da Beta 91)')

# --- 2. Matchmake clássico: bot com rating em texto é sorteável -------------
with get_db ()as conn :
    conn .execute ("DELETE FROM classic_bots WHERE username = 'audit92a'")
    for num ,rating in ((1 ,sqlite3 .Binary (b'500')),(2 ,sqlite3 .Binary (b'1500'))):
        conn .execute ("INSERT INTO classic_bots (username, bot_number, mode, name_pt, name_en, name_es, name_fr, rating, style) "
        "VALUES ('audit92a', ?, 'blitz', 'B', 'B', 'B', 'B', ?, 'aggressive')",(num ,rating ))
with get_db ()as conn :
# Consulta exata do endpoint (com CAST): inclui os dois bots em BLOB.
    got =[r ['bot_number']for r in conn .execute (
    "SELECT bot_number FROM classic_bots WHERE username = 'audit92a' AND mode = 'blitz' "
    "AND CAST(rating AS INTEGER) BETWEEN 0 AND 2147483647 ORDER BY bot_number").fetchall ()]
    # Consulta antiga (crua): excluía os dois — o bug reproduzido.
    old_got =[r ['bot_number']for r in conn .execute (
    "SELECT bot_number FROM classic_bots WHERE username = 'audit92a' AND mode = 'blitz' "
    "AND rating BETWEEN 0 AND 2147483647 ORDER BY bot_number").fetchall ()]
check (got ==[1 ,2 ]and old_got ==[],
'backend: consulta do matchmake (CAST) inclui bot com rating em BLOB')
limiter ._requests .clear ()
rm =a .post ('/classic/matchmake',json ={'mode':'blitz','min_offset':-9999 ,'max_offset':9999 })
mm =rm .get_json ()or {}
check (rm .status_code ==200 and mm .get ('success')is True and (mm .get ('bot')or {}).get ('number')is not None ,
'backend: matchmake clássico responde com bot')
check ('CAST(rating AS INTEGER) BETWEEN'in user_py ,'estrutural: BETWEEN do matchmake com CAST')
check ('MIN(CAST(rating AS INTEGER))'in user_py ,'estrutural: span MIN/MAX do matchmake com CAST')

# --- 3. Revogação de selo no boot com CAST -----------------------------------
with get_db ()as conn :
    for i in range (3 ):
        conn .execute (
        "INSERT INTO games (id, creator_user, white_user, black_user, game_type, status, winner, bot_seal, restored, assisted) "
        "VALUES (?,?,?,?, 'bot','finished','white','R92',?,0)",
        (f'g92seal{i }','audit92a','audit92a','Bot:1',sqlite3 .Binary (b'0')))
    conn .execute ("INSERT INTO achievements (username, seal) VALUES ('audit92a', 'R92')")
    for i in range (3 ):
        conn .execute (
        "INSERT INTO games (id, creator_user, white_user, black_user, game_type, status, winner, bot_seal, restored, assisted) "
        "VALUES (?,?,?,?, 'bot','finished','white','R92P',1,0)",
        (f'g92sealp{i }','audit92a','audit92a','Bot:1'))
    conn .execute ("INSERT INTO achievements (username, seal) VALUES ('audit92a', 'R92P')")
    revoke_unearned_seals (conn )
    seals ={r ['seal']for r in conn .execute ("SELECT seal FROM achievements WHERE username = 'audit92a'").fetchall ()}
check ('R92'in seals ,'backend: revogação mantém selo ganho com restored em BLOB')
check ('R92P'not in seals ,'backend: revogação segue apagando selo sem vitórias limpas')
check ('CAST(restored AS INTEGER)'in db_py and 'CAST(assisted AS INTEGER)'in db_py ,# Beta 145: consulta agregada sem alias
'estrutural: revogação com CAST nas flags')

# --- 4. Promo unlock_all com coins em BLOB não trava em 400 ------------------
PROMO_CODES ['testunlock92']={'type':'unlock_all','max_global_uses':None ,'set_coins':2000 ,'description':'teste'}
try :
    with get_db ()as conn :
        conn .execute ("UPDATE users SET coins = ? WHERE username = 'audit92b'",(sqlite3 .Binary (b'500'),))
    limiter ._requests .clear ()
    rp =b .post ('/redeem_promo',json ={'code':'testunlock92'})
    promo_data =rp .get_json ()or {}
    rme =b .get ('/auth/me');me_b =rme .get_json ()or {}
    check (rp .status_code ==200 and promo_data .get ('success')is True ,
    'backend: unlock_all aplica com coins em BLOB (sem 400 eterno)')
    check (me_b .get ('coins')==2000 ,'backend: saldo do unlock_all aplicado')
finally :
    PROMO_CODES .pop ('testunlock92',None )
check ('COALESCE(CAST(coins AS INTEGER), 0) = ?'in user_py ,'estrutural: guarda do unlock_all com CAST')

# --- 5. Débitos guardados com CAST (compra sem saldo em texto) ---------------
cheapest =min (SHOP_ITEMS .items (),key =lambda kv :kv [1 ])[0 ]# valores são o preço (int)
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins = ? WHERE username = 'audit92a'",(sqlite3 .Binary (b'5'),))
limiter ._requests .clear ()
rc =a .post ('/purchase',json ={'item':cheapest })
check (rc .status_code ==400 ,'backend: compra sem saldo (coins em BLOB) é recusada')
check (user_py .count ('COALESCE(CAST(coins AS INTEGER), 0) >= ?')>=2 ,
'estrutural: guardas de débito (nome/compra) com CAST')

# --- 6/7. Senha em BLOB: login, troca e /auth/me -----------------------------
hash_bytes =generate_password_hash (PASSWORD ).encode ()
with get_db ()as conn :
    conn .execute ("UPDATE users SET password = ? WHERE username = 'audit92b'",(sqlite3 .Binary (hash_bytes ),))
c92 =client ();limiter ._requests .clear ()
rl =c92 .post ('/login',json ={'username':'audit92b','password':PASSWORD })
check (rl .status_code ==200 ,'backend: login com senha em BLOB não derruba (sem 500)')
with get_db ()as conn :
    conn .execute ("UPDATE users SET password = ? WHERE username = 'audit92a'",(sqlite3 .Binary (hash_bytes ),))
limiter ._requests .clear ()
rchg =a .post ('/account/password',json ={'current_password':PASSWORD ,'new_password':'Nova@92x'})
check (rchg .status_code ==200 and (rchg .get_json ()or {}).get ('success')is True ,
'backend: troca de senha com hash em BLOB não derruba (sem 500)')
with get_db ()as conn :
    conn .execute ("UPDATE users SET password = ? WHERE username = 'audit92a'",
    (generate_password_hash (PASSWORD ),))
    conn .execute ("UPDATE users SET display_name = ?, bio = ?, inventory = ?, avatar = ?, avatar_hash = '' WHERE username = 'audit92b'",
    (sqlite3 .Binary (b'Bob92'),sqlite3 .Binary (b'bio92'),sqlite3 .Binary (b'[]'),sqlite3 .Binary (b'ava92.png')))# Beta 307: legado pre-305 com hash vazio (escritor real grava avatar+hash juntos)
rme2 =b .get ('/auth/me');me2 =rme2 .get_json ()or {}
# Beta 297: audit92b resgatou unlock_all acima, entao o /auth/me
# entrega catalogo premium + 100 pentacoins (retroativo) mesmo com
# inventory gravado em BLOB '[]'.
check (rme2 .status_code ==200 and me2 .get ('display_name')=='Bob92'and me2 .get ('bio')=='bio92'
and 'banner_penta_aurora'in (me2 .get ('inventory')or [])
and me2 .get ('pentacoins')==100 and me2 .get ('avatar')=='ava92.png',
'backend: /auth/me decodifica textos em BLOB sem 500')
with get_db ()as conn :
    conn .execute ("UPDATE users SET display_name = username, bio = '', inventory = '[]', avatar = '' WHERE username = 'audit92b'")
check ("isinstance(stored_password, bytes)"in db_py ,'estrutural: boot decodifica senha legada em BLOB')
check ('as_text as _as_text'in auth_py ,'estrutural: _as_text no auth (Beta 95: core/sanitize)')

# --- 8/9. Clubes: muted_until e senha do clube em BLOB -----------------------
with get_db ()as conn :
    conn .execute ("INSERT INTO clubs (id, name, leader, recruiting_open, member_count) VALUES (9201,'Mute92','audit92a',1,2)")
    conn .execute ("INSERT INTO club_members (club_id, username, role) VALUES (9201,'audit92a','leader')")
    conn .execute ("INSERT INTO club_members (club_id, username, role) VALUES (9201,'audit92b','member')")
    conn .execute ("UPDATE club_members SET muted_until = ? WHERE club_id = 9201 AND username = 'audit92b'",
    (sqlite3 .Binary (b'2999-01-01 00:00:00'),))
limiter ._requests .clear ()
rmsg =b .post ('/clubs/9201/message',json ={'content':'oi92'})
check (rmsg .status_code ==403 ,'backend: muted_until em BLOB silencia sem 500 (Beta 116 S6)')
with get_db ()as conn :
    conn .execute ("UPDATE club_members SET muted_until = 'abc' WHERE club_id = 9201 AND username = 'audit92b'")
limiter ._requests .clear ()
rmsg2 =b .post ('/clubs/9201/message',json ={'content':'oi92b'})
check (rmsg2 .status_code ==200 ,"backend: muted_until 'abc' não silencia para sempre")
with get_db ()as conn :
    conn .execute ("UPDATE club_members SET muted_until = '2999-01-01 00:00:00' WHERE club_id = 9201 AND username = 'audit92b'")
limiter ._requests .clear ()
rmsg3 =b .post ('/clubs/9201/message',json ={'content':'oi92c'})
check (rmsg3 .status_code ==403 ,'backend: silêncio válido segue bloqueando')
with get_db ()as conn :
    conn .execute ("UPDATE club_members SET muted_until = NULL WHERE club_id = 9201 AND username = 'audit92b'")
    club_hash =generate_password_hash ('clube92').encode ()
    conn .execute ("INSERT INTO clubs (id, name, leader, recruiting_open, member_count, privacy, password_hash, min_rating) "
    "VALUES (9202,'Senha92','audit92a',1,1,'private_password',?,0)",(sqlite3 .Binary (club_hash ),))
limiter ._requests .clear ()
rjw =b .post ('/clubs/join',json ={'club_id':9202 ,'password':'errada'})
check (rjw .status_code ==403 ,'backend: senha do clube em BLOB recusa errada com 403 (sem 500)')
limiter ._requests .clear ()
rjc =b .post ('/clubs/join',json ={'club_id':9202 ,'password':'clube92'})
check (rjc .status_code ==200 ,'backend: senha do clube em BLOB aceita a correta')
check ('def _club_is_muted'in social_py ,'estrutural: helper de silêncio no social')

# --- 10. classic_mode em texto não classifica amigável como Bermuda ----------
with get_db ()as conn :
    conn .execute (
    "INSERT INTO games (id, creator_user, white_user, black_user, game_type, status, winner, rated, classic_mode) "
    "VALUES ('g92hist','audit92a','audit92a','audit92b','pvp','finished','white',0,?)",
    (sqlite3 .Binary (b'0'),))
limiter ._requests .clear ()
rprof =b .get ('/players/audit92a');prof =rprof .get_json ()or {}
entry =find_game_entry (prof ,'g92hist')
check (rprof .status_code ==200 and entry is not None and entry .get ('kind')=='friendly',
'backend: classic_mode BLOB 0 é partida amigável no histórico')

# --- 11. Presença em BLOB não aparece online na busca ------------------------
with get_db ()as conn :
    conn .execute ("INSERT INTO user_presence (username, last_seen_at) VALUES ('audit92a', ?) "
    "ON CONFLICT(username) DO UPDATE SET last_seen_at = excluded.last_seen_at",
    (sqlite3 .Binary (b'2000-01-01 00:00:00'),))
limiter ._requests .clear ()
rsearch =b .get ('/users/search?username=audit92b&query=audit92a')
search_data =rsearch .get_json ()or {}
found =[u for u in search_data .get ('users',[])if u .get ('username')=='audit92a']
check (rsearch .status_code ==200 and found and found [0 ].get ('online')is False ,
'backend: presença em BLOB antiga não aparece online na busca')
check ('CAST(p.last_seen_at AS TEXT)'in social_py and 'CAST(last_seen_at AS TEXT)'in social_py ,
'estrutural: presença com CAST nas consultas SQL')

# --- 12/13. Frontend: guardas de partida, entrada e travas -------------------
for var in ('claimGameId','drawGameId','tbGameId','tbReqGameId','claimDrawGameId',
'offerGameId','resignGameId','abortGameId'):
    check (f'{var } !== currentGameId'in html ,f'frontend: guarda de partida em {var }')
check ('let gameEntrySeq = 0;'in html and 'gameEntrySeq++'in html ,
'frontend: sequenciador de entrada em partida')
check ('if (matchActive) return false;'in html ,'frontend: entrada não marca lançado em partida')
check ('marca só quando a entrada realmente começa'in html ,'frontend: marcação de lançado dentro da entrada')
check ('launchedDirectChallengeGames.add(challenge.game_id)'not in html 
and 'launchedDirectChallengeGames.add(data.game_id)'not in html 
and 'launchedRematchGames.add(update.game_id)'not in html ,
'frontend: sem pré-marcação de lançado nos chamadores')
check ('modal fechado no meio da consulta'in html ,'frontend: poll do link respeita o modal fechado')
check ('friendReqSeq !== userSearchSeq'in html ,'frontend: envio de amizade com sequência')
check ('redeemBusy'in html and 'profileNameBusy'in html and 'profileBioBusy'in html ,'frontend: travas de duplo envio')
check ('renderAchievementsArea([])'not in html ,'frontend: conquistas sem piscada de bloqueados')
check ('if (viewing) markAchievementsSeen();'in html ,'frontend: conquistas sem visto falso')# Beta 294

if errors :
    print (f'\nFALHOU: {len (errors )} check(s)')
    sys .exit (1 )
print ('\nOK: todos os checks da Beta 92 passaram')
