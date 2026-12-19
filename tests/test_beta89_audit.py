"""Beta 89: resíduos de dados corrompidos nas famílias das Betas 80-88.

1. freeze_clocks_after_downtime somava o downtime a last_move_time em
   texto ('abc' virava 0 no SQLite -> instante ~1970 -> timeout espúrio
   liquidado no poll seguinte). Só congela epoch plausível (CAST BETWEEN).
2. `rated` cru do banco decidia liquidação de rating oficial: texto
   truthy ('0' como BLOB, que sobrevive à afinidade INTEGER) numa partida
   amigável liquidava rating online. Todos os usos passam por _safe_int.
3. Aceite de guerra de clube com duration_hours corrompida (texto ou
   infinito REAL) respondia HTTP 500 e a guerra nunca começava; saneada
   para 1-168h (padrão 24) como no declare. Payload também saneado.
4. Missão rating_peak com progress/completed NULL ficava inconclusível
   para sempre (guarda `progress = NULL` nunca casa); COALESCE+CAST
   espelha o sync de Estudos da Beta 86.
5. Payloads vazavam colunas cruas: resumo de rating (delta/new_rating),
   tempos de /game/active, histórico do jogador, partidas de amigos,
   presente nas notificações (item_price/fee), my_vote da enquete e
   flags booleanas do /auth/me (is_admin '0' dizia true).

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta93.db python3 tests/test_beta93_audit.py
"""
import os 
import sys 
import time 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
from core .db import get_db ,freeze_clocks_after_downtime # noqa: E402
from core .db_postgres import translate_sql # noqa: E402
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
PASSWORD ='senha-teste-89'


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
html =__import__ ('i18n_fonte').com_dicionarios (html )# Beta 293 (item 6): dicionarios em static/i18n/
game_py =read ('blueprints','game.py')
social_py =read ('blueprints','social.py')

# --- Versão (atualizada na Beta 89) -----------------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'?v={ASSET_V}'in html and '?v=beta88'not in html ,f'assets ?v={ASSET_V}')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v89')
check (f'?v={ASSET_V}'in read ('static','sw.js'),'precache do SW em beta93')

a =client ();register (a ,'audit89a')
b =client ();register (b ,'audit89b')
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins = 5000 WHERE username IN ('audit89a', 'audit89b')")
    # PvP exige conta Google vinculada (mesmo padrão do teste da Beta 52).
    conn .execute ("UPDATE users SET google_sub = 'g89a' WHERE username = 'audit89a'")
    conn .execute ("UPDATE users SET google_sub = 'g89b' WHERE username = 'audit89b'")

    # --- 1) Freeze não corrompe last_move_time em texto --------------------------
now =time .time ()
with get_db ()as conn :
    conn .execute (
    "INSERT INTO games (id, white_user, black_user, creator_user, game_type, status, last_move_time) "
    "VALUES ('freeze89podre', 'audit89a', 'audit89b', 'audit89a', 'pvp', 'active', 'abc')")
    conn .execute (
    "INSERT INTO games (id, white_user, black_user, creator_user, game_type, status, last_move_time) "
    "VALUES ('freeze89boa', 'audit89a', 'audit89b', 'audit89a', 'pvp', 'active', ?)",
    (now -3600 ,))
    conn .execute (
    "INSERT INTO server_state (key, value) VALUES ('last_heartbeat', ?) "
    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",(repr (now -3600 ),))
    conn .execute ("DELETE FROM server_state WHERE key = 'downtime_applied_for'")
applied =freeze_clocks_after_downtime ()
with get_db ()as conn :
    podre =conn .execute ("SELECT last_move_time AS v FROM games WHERE id = 'freeze89podre'").fetchone ()['v']
    boa =conn .execute ("SELECT last_move_time AS v FROM games WHERE id = 'freeze89boa'").fetchone ()['v']
check (applied >3000 ,f'freeze aplicou o downtime (veio {applied })')
check (podre =='abc',f"freeze: last_move_time texto 'abc' intacto (veio {podre !r })")
check (abs (boa -now )<120 ,f'freeze: partida boa empurrada para perto de agora (veio {boa })')
trad =translate_sql (
"UPDATE games SET last_move_time = last_move_time + ? WHERE status = 'active' "
"AND CAST(last_move_time AS REAL) BETWEEN 100000000 AND 4102444800")
check ('BETWEEN 100000000 AND 4102444800'in trad .sql ,'freeze: guarda CAST/BETWEEN passa pelo tradutor PG')
with get_db ()as conn :
    conn .execute ("DELETE FROM games WHERE id IN ('freeze89podre', 'freeze89boa')")

    # --- 2) rated em texto truthy não liquida rating oficial ---------------------
limiter ._requests .clear ()
created =a .post ('/game/create',json ={'mode':'pvp','rated':False ,'time_control':'180,2','color':'white'})
gid =created .get_json ()['game_id']
limiter ._requests .clear ()
check (b .post (f'/game/{gid }/join',json ={}).status_code ==200 ,'bob entra na amigável')
with get_db ()as conn :
# BLOB '0' sobrevive à afinidade INTEGER e é truthy em Python.
    conn .execute ("UPDATE games SET rated = CAST('0' AS BLOB) WHERE id = ?",(gid ,))
    antes ={r ['username']:r ['rating']for r in conn .execute (
    "SELECT username, rating FROM users WHERE username IN ('audit89a', 'audit89b')").fetchall ()}
limiter ._requests .clear ()
r =a .post (f'/game/{gid }/resign',json ={})
check (r .status_code ==200 ,f'amigável com rated texto termina por desistência (veio {r .status_code })')
with get_db ()as conn :
    rows =conn .execute ("SELECT COUNT(*) AS n FROM game_rating_results WHERE game_id = ?",(gid ,)).fetchone ()['n']
    depois ={r ['username']:r ['rating']for r in conn .execute (
    "SELECT username, rating FROM users WHERE username IN ('audit89a', 'audit89b')").fetchall ()}
check (rows ==0 ,f'amigável não gera game_rating_results (veio {rows })')
check (depois ==antes ,f'amigável não mexe no rating oficial ({antes } -> {depois })')
check (not any (l .strip ().startswith ("if game['rated']:")or l .strip ().startswith ("if row['rated']")
or l .strip ()=="rated = row['rated']"for l in game_py .splitlines ()),
'estrutural: nenhum uso cru de rated no game.py')
check ('"time_initial": _clamp_time_initial(game[\'time_initial\'], GAME_PAYLOAD_DEFAULT_TIME_INITIAL_SECONDS)'in game_py ,# Beta 121; Beta 197: padrao nomeado
'estrutural: replay saneia tempos (conferência 5x)')
check ("kind = 'ranked' if _safe_int(game['rated'], 0)"in social_py ,
'estrutural: histórico do jogador saneia rated')

# --- 3) Guerra com duration_hours corrompida aceita (não 500) -----------------
limiter ._requests .clear ()
club_a =a .post ('/clubs/create',json ={'name':'Clube Alfa 89'}).get_json ()['club_id']
limiter ._requests .clear ()
club_b =b .post ('/clubs/create',json ={'name':'Clube Beta 89'}).get_json ()['club_id']
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins = 5000 WHERE username IN ('audit89a', 'audit89b')")
limiter ._requests .clear ()
war =a .post (f'/clubs/{club_a }/wars',json ={'opponent_club_id':club_b ,'duration_hours':24 })
check (war .status_code ==200 ,f'líder declara guerra (veio {war .status_code })')
war_id =war .get_json ()['war_id']
with get_db ()as conn :
    conn .execute ("UPDATE club_wars SET duration_hours = 'abc' WHERE id = ?",(war_id ,))
limiter ._requests .clear ()
r =b .post (f'/clubs/{club_b }/wars/{war_id }/respond',json ={'accept':True })
check (r .status_code ==200 ,f'aceite com duration texto não é 500 (veio {r .status_code })')
with get_db ()as conn :
    guerra =conn .execute ("SELECT status, ends_at FROM club_wars WHERE id = ?",(war_id ,)).fetchone ()
check (guerra ['status']=='active'and guerra ['ends_at'],
f"guerra ativa com fim calculado (veio {dict (guerra )})")
check ("'duration_hours': _safe_int(war['duration_hours'], CLUB_WAR_DURATION_DEFAULT_HOURS)"in social_py ,# Beta 177: constante = 24
'estrutural: payload da guerra saneia duration_hours')
check ("war_hours = min(CLUB_WAR_DURATION_MAX_HOURS, max(1, _safe_int(war['duration_hours'], CLUB_WAR_DURATION_DEFAULT_HOURS)))"in social_py ,# Beta 177: constantes 168/24
'estrutural: aceite saneia e limita duration_hours')

# --- 4) Missão rating_peak com NULL volta a concluir --------------------------
c =client ();register (c ,'audit89c')
limiter ._requests .clear ()
c .get ('/missions')
with get_db ()as conn :
    conn .execute ("UPDATE users SET rating = 900 WHERE username = 'audit89c'")
    conn .execute ("UPDATE missions SET progress = NULL, completed = NULL "
    "WHERE username = 'audit89c' AND mission_id = 81")
limiter ._requests .clear ()
r =c .get ('/missions')
check (r .status_code ==200 ,'lista de missões responde com linha NULL')
with get_db ()as conn :
    m81 =conn .execute ("SELECT progress, completed FROM missions "
    "WHERE username = 'audit89c' AND mission_id = 81").fetchone ()
    award =conn .execute ("SELECT COUNT(*) AS n FROM mission_awards "
    "WHERE username = 'audit89c' AND mission_id = 81").fetchone ()['n']
check (m81 ['progress']==500 and m81 ['completed']==1 ,
f"rating_peak NULL curada (veio {dict (m81 )})")
check (award ==1 ,f'rating_peak NULL gera o prêmio uma vez (veio {award })')
limiter ._requests .clear ()
r =c .post ('/missions/claim',json ={'mission_id':81 })
check (r .status_code ==200 ,f'resgate da missão curada funciona (veio {r .status_code })')

# --- 5a) /auth/me: flags em texto saneadas ------------------------------------
with get_db ()as conn :
    conn .execute ("UPDATE users SET is_admin = CAST('0' AS BLOB), colorblind_mode = CAST('0' AS BLOB) "
    "WHERE username = 'audit89c'")
limiter ._requests .clear ()
me =c .get ('/auth/me').get_json ()
check (me .get ('is_admin')is False ,f"is_admin texto '0' não diz true (veio {me .get ('is_admin')!r })")
check (me .get ('colorblind_mode')is False ,'colorblind_mode texto não diz true')

# --- 5b) /game/active: tempos saneados -----------------------------------------
with get_db ()as conn :
    conn .execute (
    "INSERT INTO games (id, white_user, black_user, creator_user, game_type, status, "
    "time_initial, time_increment) VALUES ('active89podre', 'audit89c', 'audit89b', 'audit89c', "
    "'pvp', 'active', 'abc', 'xyz')")
limiter ._requests .clear ()
r =c .get ('/game/active')
jogos ={j ['game_id']:j for j in r .get_json ()['games']}
podre =jogos .get ('active89podre',{})
check (podre .get ('time_initial')==180 and podre .get ('time_increment')==2 ,
f"/game/active saneia tempos (veio {podre .get ('time_initial')!r }/{podre .get ('time_increment')!r })")

# --- 5c) Resumo de rating saneado no /state -------------------------------------
with get_db ()as conn :
    conn .execute (
    "INSERT INTO games (id, white_user, black_user, creator_user, game_type, status, winner) "
    "VALUES ('sumario89', 'audit89c', 'audit89b', 'audit89c', 'pvp', 'finished', 'audit89c')")
    conn .execute (
    "INSERT INTO game_rating_results (game_id, username, kind, old_rating, new_rating, delta, phase, step, total) "
    "VALUES ('sumario89', 'audit89c', 'online', 'zzz', 'xyz', 'abc', 'calib2', 'q', 'w')")
limiter ._requests .clear ()
r =c .get ('/game/sumario89/state')
resumo =(r .get_json ()or {}).get ('rating_summary')or {}
check (r .status_code ==200 and resumo .get ('delta')==0 and resumo .get ('new_rating')==400 ,
f"rating_summary saneado (veio status={r .status_code } resumo={resumo })")

# --- 5d) Histórico do jogador e partidas de amigos -------------------------------
with get_db ()as conn :
    conn .execute (
    "INSERT INTO games (id, white_user, black_user, creator_user, game_type, status, winner, "
    "time_initial, time_increment) VALUES ('hist89', 'audit89b', 'audit89c', 'audit89b', "
    "'pvp', 'finished', 'audit89b', 'abc', 'xyz')")
    conn .execute (
    "INSERT INTO friend_requests (sender, recipient, status) VALUES ('audit89b', 'audit89c', 'accepted')")
limiter ._requests .clear ()
r =c .get ('/players/audit89c')
hist =[h for h in (r .get_json ()or {}).get ('history',[])if h .get ('game_id')=='hist89']
check (r .status_code ==200 and hist and hist [0 ]['time_initial']==180 and hist [0 ]['time_increment']==2 ,
f"histórico do jogador saneia tempos (veio {hist })")
limiter ._requests .clear ()
r =c .get ('/friends/active_games')
amigos ={j ['game_id']:j for j in (r .get_json ()or {}).get ('games',[])}
podre =amigos .get ('active89podre',{})
check (r .status_code ==200 and podre .get ('time_initial')==180 and podre .get ('time_increment')==2 ,
f"partidas de amigos saneiam tempos (veio {podre .get ('time_initial')!r })")

# --- 5e) Notificações: presente com preço/taxa podres ------------------------------
with get_db ()as conn :
    conn .execute (
    "INSERT INTO gift_requests (sender, recipient, item_id, message, item_price, fee, status) "
    "VALUES ('audit89b', 'audit89c', 'frame_oak', '', 'abc', 'xyz', 'pending')")
limiter ._requests .clear ()
r =c .get ('/notifications')
presentes =(r .get_json ()or {}).get ('gifts',[])
check (r .status_code ==200 and presentes and isinstance (presentes [0 ]['item_price'],int )
and isinstance (presentes [0 ]['fee'],int ),
f"notificações saneiam item_price/fee (veio {presentes [:1 ]})")

# --- 5f) Enquete: my_vote podre volta a None ---------------------------------------
check ("0 <= _my_vote < len(options)"in social_py ,
'estrutural: my_vote saneado (inválido vira None)')

# --- 6) Frontend: resposta fora de ordem não entra na tela errada -------------------
check ('const friendAtFetch = selectedFriend;'in html 
and 'if (friendAtFetch !== selectedFriend) return;'in html ,
'frontend: chat de amigo ignora resposta de outra conversa')
check ("chatBox.dataset.signature = '';"in html ,
'frontend: trocar de conversa limpa o balão anterior')
check ('if (gid !== currentGameId) return;'in html ,
'frontend: syncWithServerState ignora resposta de outra partida')
check ('if (gidAtFetch !== currentGameId) return;'in html ,
'frontend: poll PvP ignora resposta da partida anterior')
check ('if (gidAtFetch !== currentGameId || !spectatorMode) return;'in html ,
'frontend: poll de espectador ignora resposta atrasada')
check ('let rankedQueueCancelled = false;'in html and 'if (rankedQueueCancelled || !sessionStillCurrent(owner, generation)) return;'in html ,  # Ciclo 16: + dono/geracao
'frontend: cancelar a fila ranqueada ignora o matched em andamento')
check ('if (!data || classicMode !== selectedRankMode) return;'in html
and 'if (classicMode !== selectedRankMode) throw error;'in html ,
'frontend: ranking clássico não mistura modos em andamento')
check ('classicRankingInFlightMode !== selectedRankMode'in html ,
'frontend: trocar de modo no ranking clássico busca o modo novo')

# --- 7) Frontend: textos montados em JS traduzidos ----------------------------------
check ("localizeStaticPhrase('Coletar tudo')"in html ,'frontend: botão Coletar tudo traduzido')
check ("translateFeaturePhrase('{count} recompensa(s) coletada(s): +{reward} moedas.'"in html ,
'frontend: feedback de coleta traduzido')
check ("translateFeaturePhrase('Recompensa de {reward} moedas resgatada.'"in html ,
'frontend: feedback de resgate traduzido')
check ("localizeStaticPhrase('Este jogador ainda não adicionou uma bio.')"in html ,
'frontend: bio vazia traduzida')
check ("localizeStaticPhrase('Selo')"in html ,'frontend: Selo do cartão de bot traduzido')
check ('<span>Versão</span>'not in html and '{{ app_version }}'not in html ,
'frontend: linha de versão fora da tela de login (Beta 339 tela limpa)')
check ("localizeStaticPhrase(unlocked ? 'Desbloqueada' : 'Bloqueada')"in html 
and 'localizeSealDescription(description)'in html ,
'frontend: selos em Configurações traduzidos como na área de conquistas')
check ("localizeStaticPhrase('Rating Online')"in html 
and "translateFeaturePhrase('Calibração {step}/{total}'"in html ,
'frontend: notas de calibração do resumo traduzidas')
for frase in ('Versão','sessão salva neste aparelho','Selo','Rating Online',
'Desbloqueou: {items}!','Calibração {step}/{total}'):
# Beta 247 (fatia 8 dos +4): as 6 frases tambem entraram em
# additionalPagePhrases zh/uk/tr/ar -> 6 de featurePhrases + 4 = 10.
    check (html .count (f"'{frase }':")>=10 ,f'dicionário: {frase !r } nos 6 idiomas de featurePhrases + 4 novos')

print ()
if errors :
    print (f'{len (errors )} FALHA(s):')
    for e in errors :
        print (' -',e )
    sys .exit (1 )
print ('Beta 89: tudo ok')
