"""Beta 65: liquidação de rating com lost update entre partidas simultâneas.

Contexto: no SQLite tudo serializa (BEGIN IMMEDIATE), mas no PostgreSQL
(READ COMMITTED) cada fim de partida toma a trava ``game:{id}`` — duas
partidas do MESMO jogador terminando juntas usam travas diferentes e as
duas liquidações de rating rodam ao mesmo tempo. A liquidação lia
rating/calib2_games e gravava o valor ABSOLUTO calculado dessa leitura,
sem guarda: a segunda escrita apagava a variação da primeira (a vitória
sumia, o contador de calibração não avançava).

1. Sequência antiga reproduzida em SQL puro (duas leituras iguais, duas
   escritas absolutas -> uma variação perdida).
2. ``settle_pvp_ratings`` com uma liquidação externa injetada entre a
   leitura e a escrita (proxy sobre a conexão): a guarda ``rating = ? AND
   COALESCE(calib2_games, 0) = ?`` falha, a função relê a linha atual e
   recalcula — as duas variações somam.
3. ``settle_bermuda_rating`` idem, sequencial: duas vitórias somam no
   perfil e ``games_played`` conta as duas.
4. Guardas estruturais nas quatro liquidações de rating e na simulação
   dos bots (``classic_bots``).

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta65.db python3 tests/test_beta65_audit.py
"""
import os 
import sys 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
from core .db import get_db # noqa: E402
from core .rating import compute_update ,settle_bermuda_rating ,settle_pvp_ratings # noqa: E402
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
PASSWORD ='senha-beta65'


def read (*parts ):
    return open (os .path .join (BASE_DIR ,*parts ),encoding ='utf-8').read ()


def check (condition ,label ):
    print (('ok   'if condition else 'FALHA'),label )
    if not condition :
        errors .append (label )


def client ():
    limiter ._requests .clear ()
    return app .test_client ()


    # --- A: sequência antiga (lost update) --------------------------------------
with get_db ()as conn :
    conn .execute ("INSERT OR IGNORE INTO users (username, password, coins, rating, calib_base_rating, calib2_games) "
    "VALUES ('seq65', 'x', 100, 400, 0, 0)")
    conn .execute ("UPDATE users SET rating = 400, calib_base_rating = 0, calib2_games = 0 WHERE username = 'seq65'")
    row =conn .execute ("SELECT rating, calib_base_rating, calib2_games FROM users WHERE username = 'seq65'").fetchone ()
    res =compute_update (row ['rating'],row ['calib_base_rating']or 0 ,row ['calib2_games']or 0 ,400 ,1.0 )
    for _ in range (2 ):# duas liquidações sobre a MESMA leitura, escrita absoluta (código antigo)
        conn .execute ("UPDATE users SET rating = ?, calib_base_rating = ?, calib2_games = ? WHERE username = 'seq65'",
        (res ['new_rating'],res ['base_rating'],res ['calib2_games']))
    lost =conn .execute ("SELECT calib2_games FROM users WHERE username = 'seq65'").fetchone ()['calib2_games']
check (lost ==1 ,f'sequência antiga perde uma variação (calib2_games={lost }, esperado 1)')

# --- B: settle_pvp_ratings com liquidação externa no meio --------------------
alice ,bob =client (),client ()
check (alice .post ('/register',json ={'username':'alice65','password':PASSWORD }).status_code ==200 ,'registra alice65')
check (bob .post ('/register',json ={'username':'bob65','password':PASSWORD }).status_code ==200 ,'registra bob65')


class InjectOnce :
    """Proxy: na primeira escrita guardada de rating da alice, outra liquidação
    (de outra partida) grava antes — como no PostgreSQL entre duas travas game:{id}."""

    def __init__ (self ,real ):
        self ._real =real 
        self .injected =False 

    def execute (self ,sql ,params =()):
        if not self .injected and 'UPDATE online_profiles SET rating'in sql and 'alice65'in params :# Beta 294
            self .injected =True 
            self ._real .execute (
            "UPDATE online_profiles SET rating = 500, calib_base_rating = 400, calib2_games = 1 WHERE username = 'alice65' AND mode = 'blitz'")
            self ._real .execute (
            "UPDATE users SET rating = 500, calib_base_rating = 400, calib2_games = 1 WHERE username = 'alice65'")
        return self ._real .execute (sql ,params )

    def __getattr__ (self ,name ):
        return getattr (self ._real ,name )


with get_db ()as real :
    proxy =InjectOnce (real )
    real .execute ("INSERT OR IGNORE INTO games (id,white_user,black_user,creator_user) "
    "VALUES (?,?,?,?)",('game65a','alice65','bob65','alice65'))# Beta 123: settle exige partida real
    settle_pvp_ratings (proxy ,'game65a','alice65','bob65','white')
    check (proxy .injected ,'injeção da liquidação externa aconteceu')
    row =real .execute ("SELECT rating, calib2_games FROM users WHERE username = 'alice65'").fetchone ()
    # alice venceu: a liquidação externa levou 400->500 (calib2=1); a desta partida
    # relê 500 e soma a segunda variação em vez de voltar a 500.
    check (row ['calib2_games']==2 and row ['rating']>500 ,
    f"duas variações somam após a guarda (rating={row ['rating']}, calib2_games={row ['calib2_games']})")
    recorded =real .execute (
    "SELECT delta, new_rating FROM game_rating_results WHERE game_id = 'game65a' AND username = 'alice65'").fetchone ()
    check (recorded is not None and recorded ['new_rating']==row ['rating']and recorded ['delta']>0 ,
    'resultado gravado reflete a linha relida')

    # Fluxo normal continua: segunda partida ranqueada sequencial soma de novo.
with get_db ()as real :
    real .execute ("INSERT OR IGNORE INTO games (id,white_user,black_user,creator_user) "
    "VALUES (?,?,?,?)",('game65b','alice65','bob65','alice65'))# Beta 123: settle exige partida real
    settle_pvp_ratings (real ,'game65b','alice65','bob65','white')
    row =real .execute ("SELECT rating, calib2_games FROM users WHERE username = 'alice65'").fetchone ()
    check (row ['calib2_games']==3 ,f"liquidação sequencial seguinte avança (calib2_games={row ['calib2_games']})")
    # Repetir a mesma partida não liquida de novo.
    before =row ['rating']
    settle_pvp_ratings (real ,'game65b','alice65','bob65','white')
    row =real .execute ("SELECT rating FROM users WHERE username = 'alice65'").fetchone ()
    check (row ['rating']==before ,'mesma partida não liquida duas vezes')

    # --- C: settle_bermuda_rating sequencial soma as duas vitórias ----------------
with get_db ()as conn :
    conn .execute ("INSERT OR IGNORE INTO classic_profiles (username, mode, rating, calib_base_rating, calib2_games, games_played) "
    "VALUES ('alice65', 'blitz', 400, 0, 0, 0)")
    conn .execute ("UPDATE classic_profiles SET rating = 400, calib_base_rating = 0, calib2_games = 0, games_played = 0 "
    "WHERE username = 'alice65' AND mode = 'blitz'")
    conn .execute ("INSERT OR IGNORE INTO games (id,white_user,black_user,creator_user) "
    "VALUES (?,?,?,?)",('berm65a','alice65','Bot:1','alice65'))# Beta 123: settle exige partida real
    d1 =settle_bermuda_rating (conn ,'berm65a','bot','blitz',1 ,400 ,'alice65','Bot:1','white',{'blitz'})
    conn .execute ("INSERT OR IGNORE INTO games (id,white_user,black_user,creator_user) "
    "VALUES (?,?,?,?)",('berm65b','alice65','Bot:1','alice65'))# Beta 123: settle exige partida real
    d2 =settle_bermuda_rating (conn ,'berm65b','bot','blitz',1 ,400 ,'alice65','Bot:1','white',{'blitz'})
    prof =conn .execute ("SELECT rating, calib2_games, games_played FROM classic_profiles "
    "WHERE username = 'alice65' AND mode = 'blitz'").fetchone ()
    check (d1 >0 and d2 >0 and prof ['calib2_games']==2 and prof ['games_played']==2 and prof ['rating']>500 ,
    f"Bermuda soma duas vitórias (rating={prof ['rating']}, calib2={prof ['calib2_games']}, jogos={prof ['games_played']})")

    # --- F: progresso de missão com outra partida no meio ---------------------------
from blueprints .game import update_missions_progress # noqa: E402


class InjectMissionOnce :
    """Proxy de conexão/cursor: na primeira escrita do progresso da missão 6
    ('Jogue três partidas'), outra partida do mesmo jogador grava antes."""

    def __init__ (self ,real ):
        self ._real =real 
        self .injected =False 

    def cursor (self ):
        outer =self 

        class Cursor :
            def execute (self_ ,sql ,params =()):
                if not outer .injected and 'UPDATE missions SET progress'in sql and len (params )>3 and params [3 ]==6 :
                    outer .injected =True 
                    outer ._real .execute (
                    "UPDATE missions SET progress = progress + 1 WHERE username = 'alice65' AND mission_id = 6")
                return outer ._real .execute (sql ,params )

            def __getattr__ (self_ ,name ):
                return getattr (outer ._real ,name )

        return Cursor ()

    def __getattr__ (self ,name ):
        return getattr (self ._real ,name )


with get_db ()as real :
    proxy =InjectMissionOnce (real )
    # Beta 121: missao games exige 10+ meios-lances validos (resign sem lances nao farma).
    update_missions_progress (proxy ,'alice65','blitz',400 ,'win','white','resign',[{'uci':u }for u in ('e2e4','e7e5','g1f3','b8c6','f1b5','a7a6','b5a4','g8f6','e1g1','f8e7')])# Beta 135: historico legal (replay)
    check (proxy .injected ,'injeção no progresso da missão aconteceu')
    prog =real .execute ("SELECT progress FROM missions WHERE username = 'alice65' AND mission_id = 6").fetchone ()['progress']
    # Externo somou 1 (0->1); esta partida relê e soma o dela (1->2) em vez de gravar 1.
    check (prog ==2 ,f'progresso da missão soma as duas partidas (progress={prog }, esperado 2)')

    # --- D: guardas estruturais ----------------------------------------------------
rating_py =read ('core','rating.py')
# Beta 78: a guarda passou a COALESCE(rating, 400) (rating NULL não casa em
# rating = ?) — a intenção (guardar pelo valor lido) continua a mesma.
check ("WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ? AND COALESCE(rating, 400) = ? AND COALESCE(calib2_games, 0) = ?"in rating_py ,
'liquidação online guardada por rating+calib2_games')
check ("AND COALESCE(rating, 400) = ? AND COALESCE(calib2_games, 0) = ?"in rating_py ,
'liquidações Bermuda guardadas por rating+calib2_games')
check ("CAST(bot_number AS INTEGER) = ? AND rating = ?"in rating_py ,'rating do bot Bermuda guardado pelo rating lido')
user_py =read ('blueprints','user.py')
check ("AND rating = CASE bot_number"in user_py and 'initial_ratings'in user_py 
and '_changed_bots'in user_py ,# Beta 299: escrita em lote so dos mudados
'simulação dos bots grava guardada pelo rating inicial')
# Beta 121: gemeas TEXT+BLOB dao rowcount>1 e a escrita vale (>=1 registra 1x).
check ('updated.rowcount >= 1'in rating_py ,'liquidações só registram com a escrita confirmada')
game_py =read ('blueprints','game.py')
check (game_py .count ("takeback_requested_by = ?")==1 and "AND CAST(status AS TEXT) = 'active'"in game_py ,
'pedido de voltar-lance só grava em partida ativa')
# Beta 81: a guarda virou COALESCE(progress, 0)/COALESCE(completed, 0) na
# Beta 80 (progress NULL nunca casava `progress = ?` e a missão travava);
# o comportamento (incremento sob guarda) segue provado pelos checks acima.
check ("COALESCE(progress, 0) = ? AND COALESCE(completed, 0) = 0"in game_py ,
'progresso de missão guardado pelo progresso lido (COALESCE desde a Beta 80)')

# --- E: versão beta65 ------------------------------------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'?v={ASSET_V}'in read ('static','sw.js'),'precache do SW em beta65')
check (f'?v={ASSET_V}'in read ('templates','index.html','index.html'),f'assets ?v={ASSET_V}')

print ()
if errors :
    print (f'{len (errors )} FALHA(s):')
    for e in errors :
        print (' -',e )
    sys .exit (1 )
print ('Beta 65 OK')
