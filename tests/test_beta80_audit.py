"""Beta 80: auditoria profunda (dados corrompidos em caminhos vizinhos às
liquidações, timeout de espectador sem persistir, tradutor PG, clubes/
presentes, login/sessão e tradução da tela de clubes).

Bugs reproduzidos antes da correção:
- rating/calib2 em texto nunca casava a guarda das liquidações: 10
  tentativas falhavam e o claim queimado perdia o rating da partida;
- _settle_bermuda_bot_rating com rating cru do bot derrubava o fim da
  partida Bermuda com 500 em loop (rollback após gravar o rating);
- describe_ratings com calib2_games texto matava o poll /state (500);
- time_initial/time_increment crus no resign/claim_draw/draw_offer
  (categorize_time_control) e float() cru no aceite de revanche;
- draw_offer_count cru no empate contra bot;
- guarda de missão comparava progress/completed crus: NULL nunca casa;
- timeout detectado por ESPECTADOR no /state nunca era persistido:
  partida abandonada ficava 'active' para sempre e bloqueava os dois;
- takeback request respondia sucesso sem conferir o UPDATE;
- clubes: xp/trophies/coins/rating/item_price em texto derrubavam
  /clubs/list, /clubs/ranking, detalhe, presentes e notificações;
- mensagem fixada de clube público legível por não-membro;
- LoginThrottle.reset não limpava a chave global por usuário (DoS);
- poda de sessões podia apagar o token recém-emitido;
- restauração remember podia emitir token válido durante troca de senha;
- tradutor PG: julianday(col) dependia do TimeZone da sessão; lacunas
  datetime(col,...), julianday('literal'), MIN/MAX negativo, LIKE literal;
- frontend: rótulos da tela de clubes e textos visíveis em PT puro.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta80.db python3 tests/test_beta80_audit.py
"""
import json 
import os 
import sys 
import time 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
import blueprints .game as game_mod # noqa: E402
import core .rating as rating_mod # noqa: E402
from core .db import get_db # noqa: E402
from core .db_postgres import translate_sql # noqa: E402
from core .security import LoginThrottle ,limiter # noqa: E402

BASE_DIR =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
app =_install_csrf_client (xadrez .app )
errors =[]
PASSWORD ='senha-beta80'


def check (condition ,label ):
    print (('ok   'if condition else 'FALHA'),label )
    if not condition :
        errors .append (label )


def read (*parts ):
    return open (os .path .join (BASE_DIR ,*parts ),encoding ='utf-8').read ()


def make_user (name ):
    limiter ._requests .clear ()
    client =app .test_client ()
    assert client .post ('/register',json ={'username':name ,'password':PASSWORD }).status_code ==200 ,name 
    return client 


def sql (sql_text ,params =()):
    with get_db ()as conn :
        return conn .execute (sql_text ,params ).fetchall ()


        # --- 1. Liquidação online com rating/calib2 em texto -----------------------
w80 =make_user ('Liq80W')
b80 =make_user ('Liq80B')
with get_db ()as conn :
    conn .execute ("UPDATE users SET rating = 'abc', calib2_games = 'xyz' WHERE username = 'Liq80W'")
    conn .execute ("UPDATE users SET rating = 'abc', calib2_games = 'xyz' WHERE username = 'Liq80B'")
with get_db ()as conn :
    conn .execute ("INSERT OR IGNORE INTO games (id,white_user,black_user,creator_user) "
    "VALUES (?,?,?,?)",('game-liq80','Liq80W','Liq80B','Liq80W'))# Beta 123: settle exige partida real
    rating_mod .settle_pvp_ratings (conn ,'game-liq80','Liq80W','Liq80B','white')
rows =sql ("SELECT rating, calib2_games FROM users WHERE username = 'Liq80W'")
check (isinstance (rows [0 ][0 ],int )and rows [0 ][0 ]>400 ,
f'rating em texto liquidado (não perdido): {rows [0 ]}')
recs =sql ("SELECT COUNT(*) FROM game_rating_results WHERE game_id = 'game-liq80'")
check (recs [0 ][0 ]==2 ,'duas linhas de rating registradas após a cura')

# --- 2. Rating do bot Bermuda em texto não trava o fim da partida ----------
make_user ('Berm80')
with get_db ()as conn :
    conn .execute (
    "INSERT OR REPLACE INTO classic_bots (username, bot_number, mode, name_pt, name_en, name_es, name_fr, rating, style) "
    "VALUES ('Berm80', 7, 'blitz', 'Bot80', 'Bot80', 'Bot80', 'Bot80', 'abc', 'x')")
try :
    with get_db ()as conn :
        rating_mod ._settle_bermuda_bot_rating (conn ,'Berm80','blitz',7 ,400 ,1.0 )
    bot_rating =sql ("SELECT rating FROM classic_bots WHERE username = 'Berm80' AND bot_number = 7")[0 ][0 ]
    check (isinstance (bot_rating ,int ),f'bot Bermuda saneado sem exceção: {bot_rating !r }')
except Exception as exc :# noqa: BLE001
    check (False ,f'_settle_bermuda_bot_rating não levanta (levantou {exc !r })')

    # --- 3. describe_ratings com calib2_games em texto --------------------------
with get_db ()as conn :
    conn .execute ("UPDATE users SET calib2_games = 'abc', rating = 'abc' WHERE username = 'Liq80W'")
try :
    with get_db ()as conn :
        desc =rating_mod .describe_ratings (conn ,'pvp','',None ,None ,'Liq80W','Liq80B','Liq80W')
    check (isinstance (desc .get ('my_rating'),int )and isinstance (desc .get ('calibrating'),bool ),
    f'describe_ratings saneado: {desc }')
except Exception as exc :# noqa: BLE001
    check (False ,f'describe_ratings não levanta (levantou {exc !r })')

    # --- 4. Missão com progress NULL avança -------------------------------------
with get_db ()as conn :
    game_mod .update_missions_progress (conn ,'Liq80W','blitz',500 ,'win','white','checkmate',[])# Beta 129: partida real
    conn .execute ("UPDATE missions SET progress = NULL, completed = NULL WHERE username = 'Liq80W' AND mission_id = 1")
with get_db ()as conn :
    game_mod .update_missions_progress (conn ,'Liq80W','blitz',500 ,'win','white','checkmate',[])# Beta 129: partida real
prog =sql ("SELECT progress FROM missions WHERE username = 'Liq80W' AND mission_id = 1")[0 ][0 ]
check (isinstance (prog ,int )and prog >=1 ,f'progress NULL volta a avançar: {prog !r }')

# --- 5. Resign com time_initial em texto não vira 500 -----------------------
resigner =make_user ('Resign80')
limiter ._requests .clear ()
made =resigner .post ('/game/create',json ={
'mode':'bot','bot_number':1 ,'bot_rating':500 ,'time_control':'180,2','color':'white'})
check (made .status_code ==200 ,f'criar partida bot p/ resign (veio {made .status_code })')
gid =made .get_json ()['game_id']
with get_db ()as conn :
    conn .execute ("UPDATE games SET time_initial = 'abc', time_increment = 'xyz' WHERE id = ?",(gid ,))
limiter ._requests .clear ()
r =resigner .post (f'/game/{gid }/resign',json ={})
check (r .status_code ==200 ,f'resign com relógio corrompido responde 200 (veio {r .status_code })')

# --- 6. Espectador persiste e liquida o timeout uma única vez ---------------
spec =make_user ('Spec80')
with get_db ()as conn :
    conn .execute (
    "INSERT INTO friend_requests (sender, recipient, status) VALUES ('Liq80W', 'Spec80', 'accepted')")
    conn .execute (
    "INSERT INTO games (id, white_user, black_user, creator_user, creator_color, game_type, "
    "time_initial, time_increment, white_time, black_time, last_move_time, fen, history, turn, status, rated) "
    "VALUES ('game-spec80', 'Liq80W', 'Liq80B', 'Liq80W', 'white', 'pvp', 60, 0, 1, 60, ?, "
    "'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1', '[]', 'w', 'active', 1)",
    (time .time ()-5 ,))# 5s > 1s de relógio (bandeira), sem disparar o aborto de 1º lance (20s)
limiter ._requests .clear ()
r =spec .get ('/game/game-spec80/state')
check (r .status_code ==200 ,f'/state do espectador responde 200 (veio {r .status_code })')
st =sql ("SELECT status FROM games WHERE id = 'game-spec80'")[0 ][0 ]
check (st =='timeout',f'timeout persistido pelo espectador: {st !r }')
limiter ._requests .clear ()
spec .get ('/game/game-spec80/state')
recs =sql ("SELECT COUNT(*) FROM game_rating_results WHERE game_id = 'game-spec80'")
check (recs [0 ][0 ]==2 ,f'liquidação única do timeout pelo espectador ({recs [0 ][0 ]} linhas)')

# --- 7. Clubes com xp/trophies em texto + mensagem fixada só p/ membro ------
leader80 =make_user ('Clube80L')
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins = 5000 WHERE username = 'Clube80L'")
limiter ._requests .clear ()
r =leader80 .post ('/clubs/create',json ={'name':'Clube Beta80','description':'teste','badge_id':1 ,
'privacy':'public','password':'','min_rating':0 })
check (r .status_code ==200 ,f'criar clube (veio {r .status_code } {r .get_json ()})')
club_id =sql ("SELECT id FROM clubs WHERE leader = 'Clube80L'")[0 ][0 ]
with get_db ()as conn :
    conn .execute ("INSERT INTO club_messages (club_id, sender, content) VALUES (?, 'Clube80L', 'fixada secreta')",
    (club_id ,))
    msg_id =conn .execute ("SELECT id FROM club_messages WHERE club_id = ? ORDER BY id DESC LIMIT 1",
    (club_id ,)).fetchone ()[0 ]
    conn .execute ("UPDATE clubs SET pinned_message_id = ?, xp = 'abc', trophies = 'xyz' WHERE id = ?",
    (msg_id ,club_id ))
outsider =make_user ('Clube80Out')
limiter ._requests .clear ()
r =outsider .get ('/clubs/list?username=Clube80Out')
check (r .status_code ==200 ,f'/clubs/list com xp texto responde 200 (veio {r .status_code })')
limiter ._requests .clear ()
r =outsider .get ('/clubs/ranking')
check (r .status_code ==200 ,f'/clubs/ranking com xp texto responde 200 (veio {r .status_code })')
limiter ._requests .clear ()
r =outsider .get (f'/clubs/{club_id }?username=Clube80Out')
check (r .status_code ==200 ,f'detalhe com xp texto responde 200 (veio {r .status_code })')
pinned_out =(r .get_json ()or {}).get ('extra',{}).get ('pinned_message')if r .status_code ==200 else 'erro'
check (pinned_out is None ,f'fixada NÃO vaza para não-membro: {pinned_out !r }')
limiter ._requests .clear ()
r =leader80 .get (f'/clubs/{club_id }?username=Clube80L')
pinned_in =(r .get_json ()or {}).get ('extra',{}).get ('pinned_message')if r .status_code ==200 else None 
check (bool (pinned_in ),'fixada visível para membro')

# --- 8. Presente com coins/item_price em texto ------------------------------
sender80 =make_user ('Gift80S')
friend80 =make_user ('Gift80R')
with get_db ()as conn :
    conn .execute ("INSERT INTO friend_requests (sender, recipient, status) VALUES ('Gift80S', 'Gift80R', 'accepted')")
    conn .execute ("UPDATE users SET coins = 'abc' WHERE username = 'Gift80S'")
limiter ._requests .clear ()
r =sender80 .post ('/gifts',json ={'recipient':'Gift80R','item_id':'frame_bronze','message':'oi'})
check (r .status_code in (400 ,403 ),f'presente com coins texto não vira 500 (veio {r .status_code })')
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins = 5000 WHERE username = 'Gift80S'")
limiter ._requests .clear ()
r =sender80 .post ('/gifts',json ={'recipient':'Gift80R','item_id':'frame_bronze','message':'oi'})
check (r .status_code ==200 ,f'presente normal após sanear (veio {r .status_code })')
with get_db ()as conn :
    conn .execute (
    "UPDATE gift_requests SET item_price = 'abc', fee = 'xyz', created_at = datetime('now', '-30 days') "
    "WHERE recipient = 'Gift80R' AND status = 'pending'")
limiter ._requests .clear ()
r =sender80 .get ('/notifications')
check (r .status_code ==200 ,f'/notifications com estorno corrompido responde 200 (veio {r .status_code })')

# --- 9. LoginThrottle: reset limpa a chave global por usuário ---------------
throttle =LoginThrottle ()
for i in range (19 ):
    throttle .record_failure (f'10.0.0.{i }','Alvo80')
check (not throttle .is_blocked ('10.9.9.9','Alvo80'),'19 falhas distribuídas ainda não bloqueiam')
throttle .record_failure ('10.9.9.9','Alvo80')# a 20ª (ex.: erro de digitação da vítima)
check (throttle .is_blocked ('10.9.9.9','Alvo80'),'20ª falha bloqueia (teto por usuário)')
throttle .reset ('10.9.9.9','Alvo80')# login bem-sucedido da vítima
check (not throttle .is_blocked ('10.9.9.9','Alvo80'),
'reset após sucesso limpa o contador global (sem DoS de login)')

# --- 10. Tradutor PostgreSQL: timezone fixa + lacunas latentes --------------
check ("AT TIME ZONE 'utc'"in translate_sql ("SELECT julianday(queued_at) * 86400 FROM t").sql ,
'julianday(col) não depende do TimeZone da sessão')
check ("AT TIME ZONE 'utc'"in translate_sql (
"SELECT (julianday('now') - julianday(q.queued_at)) * 86400 FROM t q").sql ,
'(now - col.qualificada) * N não depende da sessão')
# Ciclo 10: datetime(col, modificador) passa pelo cast seguro
# (data impossivel vira NULL em vez de 500): to_char((CASE WHEN ...
check ('to_char((CASE WHEN created_at::text ~'in translate_sql (
"SELECT * FROM t WHERE created_at < datetime(created_at, '-7 days')").sql
and "- interval '7 day'"in translate_sql (
"SELECT * FROM t WHERE created_at < datetime(created_at, '-7 days')").sql ,
"datetime(col, '-7 days') traduz")
check ('EXTRACT(EPOCH'in translate_sql ("SELECT julianday('2026-01-01')").sql ,
"julianday('literal') traduz")
check ('LEAST(games_played, -1)'in translate_sql ("SELECT MIN(games_played, -1)").sql ,
'MIN escalar com negativo traduz')
check ("LOWER(name) LIKE LOWER('ana%%')"in translate_sql (
"SELECT * FROM t WHERE name LIKE 'ana%' COLLATE NOCASE").sql ,
'LIKE literal com COLLATE traduz')
check ('LOWER(%s) = LOWER(name)'in translate_sql (
"SELECT * FROM t WHERE ? = name COLLATE NOCASE").sql ,
'? = col COLLATE NOCASE traduz')
check (translate_sql ("SELECT MAX(rating) FROM users").sql .startswith ('SELECT MAX(rating)'),
'agregado MAX de 1 argumento intacto')

# --- 11. Guardas estruturais + frontend --------------------------------------
game_src =read ('blueprints','game.py')
check ('sent.rowcount < 1'in game_src ,'takeback request confere rowcount')# Beta 121
check ("COALESCE(progress, 0) = ?"in game_src ,'guarda de missão com COALESCE')
check ("_clamp_time_initial(row['time_initial'])"in game_src ,'resign/empates saneiam o relógio')# Beta 121
user_src =read ('blueprints','user.py')
check ('for _attempt in range(MISSION_ITEM_GRANT_WRITE_ATTEMPTS):'in user_src and 'MISSION_ITEM_GRANT_WRITE_ATTEMPTS = 10'in user_src and 'parse_inventory(row'in user_src ,
'_grant_mission_items com 10 tentativas e retorno relido')
auth_src =read ('core','auth_sessions.py')
check ('new_hash'in auth_src and 'revoke_remember_token(token)'in auth_src ,
'poda de sessões poupa o token novo; emissão revalida auth_version')
check (f'{APP_VERSION}'in read ('core','config.py'),'APP_VERSION beta.204')

html =read ('templates','index.html','index.html')
html =__import__ ('i18n_fonte').com_dicionarios (html )# Beta 293 (item 6): dicionarios em static/i18n/
for phrase in ('Classificação de clubes','Gerenciar clube','Defesa Siciliana',
'Xeque! Proteja o rei antes de qualquer plano.',
'Deseja realmente desistir da partida?'):
    check (html .count ("'"+phrase +"':")>=6 ,f'frase nos 6 idiomas de featurePhrases: {phrase }')
walker_ids =html .split ('].forEach((id, index)')[0 ][-900 :]
check ('club-search-input'in walker_ids and 'game-chat-input'in walker_ids 
and 'new-club-password'in walker_ids ,
'placeholders de clubes/conta/chat no walker')
check ("localizeStaticPhrase('Acessar')"in html
and "emptyStateHtml('/static/empty/empty_procurando.svg?v=beta346', 'Nenhum clube encontrado."in html
and 'escapeHtml(label)'in html ,
'strings JS de clubes embrulhadas (emptyStateHtml localiza)')
beta_js =read ('static','capybara-beta.js')
check ("L('Xeque! Proteja o rei"in beta_js and "L(best[1])"in beta_js ,
'capyTip e nomes de abertura traduzidos no beta.js')
check ('clubWdlLetters'in html ,'letras V/E/D por idioma nos clubes')
check (f'?v={ASSET_V}'in html ,f'assets ?v={ASSET_V} no template')
sw =read ('static','sw.js')
check (SW_V in sw and ASSET_V in sw ,'service worker v299 com precache beta300')# Beta 241: pino v241  # Beta 202: pino v202  # Beta 159: versão atual  # Beta 210: pino v210  # Beta 216: pino v216

print ()
if errors :
    print (f'{len (errors )} FALHA(s):')
    for err in errors :
        print (' -',err )
    sys .exit (1 )
print ('tudo ok')
