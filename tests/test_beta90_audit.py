"""Beta 90: resíduos de dados corrompidos nas famílias das Betas 80-89.

1. Cura de rating só cobria TEXTO (isinstance str): rating em BLOB ou
   calibration_games em BLOB nunca casava a guarda COALESCE e a
   liquidação se perdia em silêncio (core/rating.py). Agora cura
   qualquer não-int (padrão já usado em game.py desde a Beta 87 A1).
2. `friendly` cru decidia troféu da guerra: texto 'abc' (truthy)
   retinha o troféu do vencedor. Saneado com _safe_int nos dois usos.
3. `recruiting_open` cru abria clube fechado no join (fail-open).
   Saneado no _club_can_join e nos payloads.
4. /profile/settings vazava bgm_choice cru e flags com bool() cru
   (endpoint gêmeo do /auth/me corrigido na Beta 89).
5. Contagem "à frente" do ranking online comparava a coluna crua:
   texto ordena acima de qualquer número no SQLite.
6. calibrated/online crus no payload do ranking (texto dizia true).
7. bot_number cru nos payloads do modo clássico.

Frontend (padrão Beta 87 E1-E4):
8. Replay: botão Avaliar ficava disabled para sempre após analisar
   uma partida; resposta da análise (~40 s) sem guarda de partida
   anotava a partida errada; openGameReplay sem guarda de sequência.
9. loadFriends e loadClubInvites sem guarda anti-fora-de-ordem.
10. requestHint mostrava dica da posição anterior se o usuário
    jogasse enquanto o servidor calculava.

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
from core .rating import _settle_bermuda_bot_rating ,settle_pvp_ratings # noqa: E402
from blueprints .social import _club_can_join ,_club_finish_war # noqa: E402
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
from core .security import limiter # noqa: E402

BASE_DIR =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
app =_install_csrf_client (xadrez .app )
errors =[]
PASSWORD ='Capy!9876'# Beta 99: fora da blocklist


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


html =read ('templates','index.html','index.html')

# --- Versão (atualizada na Beta 90) -----------------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'?v={ASSET_V}'in html and '?v=beta90'not in html ,f'assets ?v={ASSET_V}')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v90')
check (f'?v={ASSET_V}'in read ('static','sw.js'),'precache do SW em beta93')

a =client ();register (a ,'audit90a')
b =client ();register (b ,'audit90b')

# --- 1a. Rating BLOB do vencedor: cura e liquida (antes: perdido) ----------
with get_db ()as conn :
    conn .execute ("UPDATE users SET rating = ? WHERE username = 'audit90a'",(sqlite3 .Binary (b'abc'),))
    conn .execute ("UPDATE users SET rating = 400 WHERE username = 'audit90b'")
    conn .execute ("INSERT OR IGNORE INTO games (id,white_user,black_user,creator_user) "
    "VALUES (?,?,?,?)",('game90blob','audit90a','audit90b','audit90a'))# Beta 123: settle exige partida real
    settle_pvp_ratings (conn ,'game90blob','audit90a','audit90b','white')
    row =conn .execute ("SELECT rating, typeof(rating) AS t FROM users WHERE username = 'audit90a'").fetchone ()
    n =conn .execute ("SELECT COUNT(*) AS n FROM game_rating_results WHERE game_id = 'game90blob' AND username = 'audit90a'").fetchone ()['n']
check (row ['t']=='integer'and row ['rating']!=400 and n ==1 ,
'backend: rating BLOB curado e liquidado uma vez')

# --- 1b. Rating BLOB do bot clássico: cura e liquida -------------------------
with get_db ()as conn :
    conn .execute (
    "INSERT INTO classic_bots (username, mode, bot_number, name_pt, name_en, name_es, name_fr, rating, style) "
    "VALUES ('audit90a', 'blitz', 1, 'B', 'B', 'B', 'B', ?, 's')",(sqlite3 .Binary (b'xyz'),))
    _settle_bermuda_bot_rating (conn ,'audit90a','blitz',1 ,400 ,1.0 )
    row =conn .execute ("SELECT rating, typeof(rating) AS t FROM classic_bots WHERE username = 'audit90a' AND mode = 'blitz' AND bot_number = 1").fetchone ()
check (row ['t']=='integer','backend: rating BLOB do bot curado para inteiro')

# Beta 155 (300#44): calibracao 1 removida do codigo; o cenario
# antigo desta secao testava funcao morta atras de flag desligada.
# --- 2. friendly em texto não retém o troféu ---------------------------------
with get_db ()as conn :
    conn .execute ("INSERT INTO clubs (id, name, leader, trophies) VALUES (9201, 'ClubA90', 'audit90a', 5)")
    conn .execute ("INSERT INTO clubs (id, name, leader, trophies) VALUES (9202, 'ClubB90', 'audit90b', 5)")
    conn .execute ("INSERT INTO club_wars (id, club_a, club_b, status, friendly, created_by) VALUES (9201, 9201, 9202, 'active', 'abc', 'audit90a')")
    conn .execute ("INSERT INTO club_war_games (war_id, game_id, points_a, points_b, white_user, black_user, winner) "
    "VALUES (9201, 'wg90a', 1, 0, 'audit90a', 'audit90b', 'white'), (9201, 'wg90b', 1, 0, 'audit90a', 'audit90b', 'white')")
    war =conn .execute ("SELECT * FROM club_wars WHERE id = 9201").fetchone ()
    _club_finish_war (conn ,war ,9201 )
    trophies =conn .execute ("SELECT trophies FROM clubs WHERE id = 9201").fetchone ()['trophies']
check (trophies ==6 ,'backend: guerra ranqueada com friendly texto paga o troféu')

# --- 3. recruiting_open em texto não abre clube fechado ----------------------
with get_db ()as conn :
    conn .execute ("INSERT INTO clubs (id, name, leader, recruiting_open) VALUES (9203, 'ClubC90', 'audit90a', 'abc')")
    club =conn .execute ("SELECT * FROM clubs WHERE id = 9203").fetchone ()
    with app .app_context ():
        err =_club_can_join (conn ,club ,'audit90b')
check (err is not None and err [1 ]==403 ,'backend: recruiting_open texto nega o join (403)')

# --- 4. /profile/settings saneado --------------------------------------------
with get_db ()as conn :
    conn .execute ("UPDATE users SET bgm_choice = 'abc', skip_animation = 'xyz', confirm_moves = 'xyz', "
    "colorblind_mode = '0', show_seal = '0' WHERE username = 'audit90a'")
r =a .post ('/profile/settings',json ={'colorblind_mode':True })
d =r .get_json ()
check (r .status_code ==200 and isinstance (d .get ('bgm_choice'),int )
and d .get ('skip_animation')is False and d .get ('confirm_moves')is False ,
'backend: settings devolve bgm_choice inteiro e flags saneadas')

# --- 5+6. Ranking online: flags saneadas e contagem com CAST -----------------
with get_db ()as conn :
    conn .execute ("UPDATE users SET rating = 'abc', calibrated = 'abc' WHERE username = 'audit90a'")
    # Beta 294: rating online por classe mora em online_profiles.
    conn .execute ("UPDATE online_profiles SET rating = 'abc' WHERE username = 'audit90a'")
    conn .execute ("UPDATE users SET rating = 400 WHERE username = 'audit90b'")
r =b .get ('/ranking/online')
d =r .get_json ()
mine =[p for p in d .get ('ranking',[])if p .get ('username')=='audit90a']
check (r .status_code ==200 and mine and 'calibrated'not in mine [0 ]and mine [0 ].get ('rating')==400 ,
'backend: ranking sem calibrated (Beta 134) e rating podre vira 400')
check (d .get ('current_user_rank')==1 ,
'backend: ranking não conta rating em texto à frente do 400')

# --- 7. bot_number saneado no ranking clássico -------------------------------
with get_db ()as conn :
    conn .execute ("INSERT INTO classic_bots (username, mode, bot_number, name_pt, name_en, name_es, name_fr, rating, style) "
    "VALUES ('audit90b', 'blitz', 'x9', 'B', 'B', 'B', 'B', 500, 's')")
r =b .get ('/classic/ranking?mode=blitz')
d =r .get_json ()
bots =d .get ('bots',[])if isinstance (d ,dict )else []
check (r .status_code ==200 and all (isinstance (x .get ('number'),int )for x in bots ),
'backend: bot_number em texto sai inteiro no ranking clássico')

# --- 8-10. Frontend: guardas estruturais --------------------------------------
check ('replayOpenSeq'in html and 'analyzeBtn.disabled = false'in html ,
'frontend: replay com sequência e botão Avaliar resetado ao abrir')
check ('analyzedGameId'in html and 'replayGameId !== analyzedGameId'in html ,
'frontend: análise do replay descartada se outra partida abriu')
check ('friendsLoadSeq'in html ,'frontend: loadFriends com guarda de sequência')
check ('clubInvitesSeq'in html ,'frontend: loadClubInvites com guarda de sequência')
check ('hintFen'in html and 'game.fen() !== hintFen'in html ,
'frontend: dica descartada se a posição mudou durante o cálculo')

print ()
if errors :
    print ('FALHOU:',', '.join (errors ))
    sys .exit (1 )
print ('OK: todos os checks da Beta 90 passaram')
