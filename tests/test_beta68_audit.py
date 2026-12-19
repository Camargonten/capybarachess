"""Beta 68: criações PvP concorrentes por caminhos diferentes duplicavam
a partida ativa do mesmo jogador.

Contexto: entrar numa partida entre jogadores pode acontecer por cinco
caminhos — join pelo link, fila ranqueada (join), poll da fila
(``rematch_waiting_player``), revanche, desafio direto e desafio de
clube. Cada um conferia "ninguém tem partida ativa" sob a SUA trava
(``game:{id}``, ``rematch-pair:{a}:{b}``, trava global...) — e o poll,
sob nenhuma. As rodadas anteriores fecharam os casos SEQUENCIAIS
(Betas 60 e 62), mas no PostgreSQL (READ COMMITTED) dois caminhos
diferentes lendo "sem ativa" ao mesmo tempo passavam os dois e o
jogador terminava em duas partidas PvP ativas.

Correção: todos os caminhos de ativação tomam a trava COMUM do par
(``lock_user_games_pair``: ``user-games:{a}`` + ``user-games:{b}`` em
ordem de nome) antes da conferência de partida ativa; o poll reconfere
os dois dentro da trava e a reivindicação das vagas ganhou a guarda
``NOT EXISTS`` de partida ativa na mesma declaração.

1. Sequência antiga reproduzida em SQL puro (duas conexões): poll lê
   "sem ativa", o caminho direto commita a partida dele, o poll
   reivindica as vagas e cria a segunda — o adversário fica com duas.
2. A reivindicação nova (com o NOT EXISTS) casa 0 linhas nesse cenário.
3. Fluxos HTTP normais continuam criando exatamente uma partida ativa:
   pareamento pelo poll da fila, join pelo link e aceite de desafio
   direto.
4. Guardas estruturais: os cinco caminhos chamam
   ``lock_user_games_pair`` antes da conferência de partida ativa.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta68.db python3 tests/test_beta68_audit.py
"""
import os 
import sqlite3 
import sys 
import time 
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
from core .db import get_db # noqa: E402
from core .security import limiter # noqa: E402

BASE_DIR =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
app =_install_csrf_client (xadrez .app )
errors =[]
PASSWORD ='senha-beta68'


def read (*parts ):
    return open (os .path .join (BASE_DIR ,*parts ),encoding ='utf-8').read ()


def check (condition ,label ):
    print (('ok   'if condition else 'FALHA'),label )
    if not condition :
        errors .append (label )


def client ():
    limiter ._requests .clear ()
    return app .test_client ()


def register (c ,username ,link_google =True ):
    r =c .post ('/register',json ={'username':username ,'password':PASSWORD })
    assert r .status_code ==200 ,(username ,r .status_code ,r .get_json ())
    limiter ._requests .clear ()
    if link_google :
        with get_db ()as conn :
            conn .execute (
            "UPDATE users SET google_sub = ? WHERE username = ?",
            (f"sub-{username }",username ))
    return c 


def active_games_for (username ):
    with get_db ()as conn :
        rows =conn .execute (
        "SELECT id FROM games WHERE status = 'active' "
        "AND (white_user = ? OR black_user = ?)",
        (username ,username )).fetchall ()
    return [r ['id']for r in rows ]


def raw_conn ():
    c =sqlite3 .connect (os .environ ['DATABASE_PATH'],timeout =10 )
    c .row_factory =sqlite3 .Row 
    return c 


    # --- 1+2: sequência antiga × reivindicação nova, em SQL puro -------------
with get_db ()as conn :
    conn .execute ("INSERT INTO users (username, password, rating, google_sub) "
    "VALUES ('SeqA68', 'x', 1000, 'sub-seq68a'), ('SeqB68', 'x', 1000, 'sub-seq68b')")
    conn .execute ("INSERT INTO ranked_queue (username, rating, min_rating, max_rating, time_control, status) "
    "VALUES ('SeqA68', 1000, 900, 1100, '180,2', 'waiting'), "
    "('SeqB68', 1000, 900, 1100, '180,2', 'waiting')")

poll =raw_conn ()
seen =poll .execute (
"SELECT 1 FROM games WHERE status='active' AND (white_user IN (?,?) OR black_user IN (?,?))",
('SeqA68','SeqB68','SeqA68','SeqB68')).fetchone ()
check (seen is None ,'poll antigo lê "sem partida ativa"')
other =raw_conn ()
other .execute ("INSERT INTO games (id, white_user, black_user, creator_user, game_type, status) "
"VALUES ('seq68-direto', 'SeqB68', 'SeqA68', 'SeqA68', 'pvp', 'active')")
other .commit ();other .close ()
# Reivindicação ANTIGA (só guarda a vaga): casa 2 e criaria a segunda partida.
old_claim =poll .execute (
"UPDATE ranked_queue SET status='matched', game_id='seq68-poll' "
"WHERE username IN (?,?) AND status='waiting'",('SeqA68','SeqB68'))
check (old_claim .rowcount ==2 ,
'sequência antiga: reivindicação sem a guarda casava as duas vagas mesmo com ativa criada no meio')
poll .rollback ();poll .close ()
# Reivindicação NOVA (com NOT EXISTS): não casa com partida ativa presente.
claim_conn =raw_conn ()
new_claim =claim_conn .execute (
"""UPDATE ranked_queue SET status = 'matched', game_id = ?
       WHERE username IN (?, ?) AND status = 'waiting'
         AND NOT EXISTS (
             SELECT 1 FROM games g WHERE g.status = 'active' AND g.game_type = 'pvp'
               AND (g.white_user IN (?, ?) OR g.black_user IN (?, ?))
         )""",
('seq68-poll2','SeqA68','SeqB68','SeqA68','SeqB68','SeqA68','SeqB68'))
check (new_claim .rowcount ==0 ,
'reivindicação nova não casa quando um dos dois já está em partida ativa')
claim_conn .rollback ();claim_conn .close ()
with get_db ()as conn :
    conn .execute ("UPDATE games SET status='aborted' WHERE id='seq68-direto'")
    conn .execute ("DELETE FROM ranked_queue WHERE username IN ('SeqA68','SeqB68')")

    # --- 3a: pareamento pelo poll da fila continua funcionando ----------------
pa =register (client (),'PollA68')
pb =register (client (),'PollB68')
with get_db ()as conn :
    for name in ('PollA68','PollB68'):
        conn .execute ("UPDATE users SET rating=1000 WHERE username=?",(name ,))# Beta 134: fila segue rating da conta
        conn .execute ("INSERT INTO user_presence (username, last_seen_at) VALUES (?, CURRENT_TIMESTAMP) "
        "ON CONFLICT(username) DO UPDATE SET last_seen_at = CURRENT_TIMESTAMP",(name ,))
        conn .execute (
        "INSERT INTO ranked_queue (username, rating, min_rating, max_rating, time_control, status, queued_at, heartbeat_at) "
        "VALUES (?, 1000, 900, 1100, '180,2', 'waiting', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",(name ,))
r =pa .get ('/matchmaking/ranked/status')
limiter ._requests .clear ()
check (r .status_code ==200 and (r .get_json ()or {}).get ('status')=='matched',
f'poll pareia os dois na fila (HTTP {r .status_code }: {(r .get_json ()or {}).get ("status")})')
check (len (active_games_for ('PollA68'))==1 and len (active_games_for ('PollB68'))==1 ,
'poll criou exatamente uma partida ativa para cada um')

# --- 3b: join pelo link continua funcionando ------------------------------
lc =register (client (),'LinkA68')
ld =register (client (),'LinkB68')
r =lc .post ('/game/create',json ={'mode':'pvp','time_control':'180,2','color':'random','rated':False })
limiter ._requests .clear ()
assert r .status_code ==200 ,(r .status_code ,r .get_json ())
link_gid =r .get_json ()['game_id']
r =ld .post (f'/game/{link_gid }/join',json ={})
limiter ._requests .clear ()
check (r .status_code ==200 and (r .get_json ()or {}).get ('status')=='active',
f'join pelo link ativa normalmente (HTTP {r .status_code })')
check (active_games_for ('LinkA68')==[link_gid ]and active_games_for ('LinkB68')==[link_gid ],
'link criou exatamente uma partida ativa para os dois')

# --- 3c: aceite de desafio direto continua funcionando --------------------
da =register (client (),'DirA68')
db =register (client (),'DirB68')
# Beta 159 (500#244): desafio direto exige amizade confirmada.
with get_db ()as conn :
    conn .execute ("INSERT INTO friend_requests (sender, recipient, status) "
    "VALUES ('DirA68', 'DirB68', 'accepted')")
    conn .commit ()
db .post ('/presence/ping',json ={})
limiter ._requests .clear ()
r =da .post ('/challenges/direct',json ={'recipient':'DirB68','time_control':'180,2'})
limiter ._requests .clear ()
assert r .status_code ==200 ,(r .status_code ,r .get_json ())
challenge_id =r .get_json ()['challenge_id']
r =db .post ('/challenges/direct/respond',json ={'challenge_id':challenge_id ,'accept':True })
limiter ._requests .clear ()
check (r .status_code ==200 and (r .get_json ()or {}).get ('status')=='accepted',
f'aceite de desafio direto continua funcionando (HTTP {r .status_code })')
check (len (active_games_for ('DirA68'))==1 and len (active_games_for ('DirB68'))==1 ,
'desafio direto criou exatamente uma partida ativa para cada um')

# --- 4: guardas estruturais nos cinco caminhos ----------------------------
game_py =read ('blueprints','game.py')
social_py =read ('blueprints','social.py')
check (game_py .count ('lock_user_games_pair(conn')>=4 ,
'game.py trava o par em join, fila (join+poll) e revanche')
check (social_py .count ('lock_user_games_pair(conn')>=2 ,
'social.py trava o par em desafio direto e desafio de clube')
check ('lock_user_games_pair(conn, username, opponent'in game_py ,
'poll da fila trava o par antes de reconferir')
check ("NOT EXISTS"in game_py and "CAST(g.game_type AS TEXT) = 'pvp'"in game_py ,
'reivindicação do poll guarda partida ativa na mesma declaração')
check ('def lock_user_games_pair'in read ('core','db.py'),
'helper da trava comum existe em core/db.py')
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'?v={ASSET_V}'in read ('templates','index.html','index.html'),f'assets ?v={ASSET_V}')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v68')

print ()
if errors :
    print (f'{len (errors )} FALHA(s): {errors }')
    sys .exit (1 )
print ('Beta 68: todas as verificações passaram.')
