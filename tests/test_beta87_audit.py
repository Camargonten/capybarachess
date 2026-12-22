"""Beta 87: varredura completa (LISTA_DE_BUGS.md) — 32 bugs corrigidos.

Cada seção prova um item da lista única montada a partir das 5 áreas
(A partidas, B social/clubes, C usuário/auth, D core/engine, E frontend).
Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta88.db python3 tests/test_beta88_audit.py
"""
import os 
import sys 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import chess # noqa: E402
import xadrez # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
from core .db import get_db ,revoke_unearned_seals # noqa: E402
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
PASSWORD ='senha87!x'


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
game_py =read ('blueprints','game.py')
social_py =read ('blueprints','social.py')
user_py =read ('blueprints','user.py')

# --- Versão ---------------------------------------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'?v={ASSET_V}'in html and '?v=beta86'not in html ,f'assets ?v={ASSET_V}')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v87')

# --- A1: missão com progress/completed em texto volta a avançar ----------
from blueprints .game import update_missions_progress # noqa: E402
u87a =client ();register (u87a ,'audit87a')
with get_db ()as conn :
    conn .execute ("INSERT OR IGNORE INTO missions (username, mission_id, progress, completed) VALUES ('audit87a', 1, 'abc', 'abc')")
    update_missions_progress (conn ,'audit87a','blitz',500 ,'win','white','checkmate',[])# Beta 129: partida real
    row =conn .execute ("SELECT progress, completed, typeof(progress) AS t FROM missions WHERE username='audit87a' AND mission_id=1").fetchone ()
check (row ['t']=='integer'and row ['progress']==1 and row ['completed']==1 ,
f'A1: linha podre curada e missão avança (veio {dict (row )})')

# --- A2: fila ranqueada só aborta waiting se ainda estiver waiting --------
check ("AND CAST(status AS TEXT) = 'waiting'"in game_py and 'waiting_only'in game_py ,
'A2: ramo waiting da fila aborta só status=waiting')

# --- A3: takeback contra bot com a vez do bot é recusado ------------------
u87a2 =client ();register (u87a2 ,'audit87b')
limiter ._requests .clear ()
made =u87a2 .post ('/game/create',json ={'mode':'bot','bot_number':1 ,'bot_rating':500 ,
'time_control':'180,2','color':'white'})
gid =made .get_json ()['game_id']
board =chess .Board ()
hist =[]
for uci in ('e2e4','e7e5','g1f3'):
    move =chess .Move .from_uci (uci )
    hist .append ({'uci':uci ,'san':board .san (move ),'turn':'w'if board .turn ==chess .WHITE else 'b',
    'white_time':180 ,'black_time':180 })
    board .push (move )
import json as _json # noqa: E402
with get_db ()as conn :
    conn .execute ("UPDATE games SET history=?, fen=?, turn='b', status='active' WHERE id=?",
    (_json .dumps (hist ),board .fen (),gid ))
limiter ._requests .clear ()
r =u87a2 .post (f'/game/{gid }/takeback',json ={'action':'request'})
check (r .status_code ==409 ,f'A3: takeback com vez do bot recusado 409 (veio {r .status_code })')
with get_db ()as conn :
    row =conn .execute ("SELECT history FROM games WHERE id=?",(gid ,)).fetchone ()
check (len (_json .loads (row ['history']))==3 ,'A3: histórico intacto após recusa')

# --- A4: revogação de selo ignora vitórias assistidas ----------------------
from core .constants import SEAL_WINS_REQUIRED # noqa: E402
with get_db ()as conn :
    conn .execute ("INSERT OR IGNORE INTO achievements (username, seal) VALUES ('audit87a', 'X')")
    for i in range (SEAL_WINS_REQUIRED ):
        conn .execute (
        "INSERT INTO games (id, white_user, black_user, creator_user, game_type, bot_seal, status, winner, assisted, restored) "
        "VALUES (?, 'audit87a', 'bot', 'audit87a', 'bot', 'X', 'checkmate', 'white', 1, 0)",(f'a4-{i }',))
    revoke_unearned_seals (conn )
    kept =conn .execute ("SELECT 1 FROM achievements WHERE username='audit87a' AND seal='X'").fetchone ()
check (kept is None ,'A4: selo só com vitórias assistidas é revogado')

# --- A5: anti-oráculo sem janela de 200 ------------------------------------
check ('ORDER BY updated_at DESC LIMIT 200'not in game_py and 'substr(CAST(fen AS TEXT), 1, 32)'in game_py ,# Beta 136: prefixo fixo c/ indice
'A5: busca dirigida por substr, sem LIMIT 200')
alt =client ();register (alt ,'audit87alt')
target_fen ='rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2'
with get_db ()as conn :
    conn .execute (
    "INSERT INTO games (id, white_user, black_user, creator_user, status, game_type, rated, fen, history, turn, time_initial, time_increment) "
    "VALUES ('a5-target', 'audit87a', 'audit87b', 'audit87a', 'active', 'pvp', 1, ?, '[]', 'w', 180, 2)",(target_fen ,))
    for i in range (205 ):
        conn .execute (
        "INSERT INTO games (id, white_user, black_user, creator_user, status, game_type, rated, fen, history, turn, time_initial, time_increment, updated_at) "
        "VALUES (?, 'audit87a', 'audit87b', 'audit87a', 'active', 'pvp', 1, '8/8/8/8/8/8/8/8 w - - 0 1', '[]', 'w', 180, 2, datetime('now', '+1 hour'))",
        (f'a5-{i }',))
limiter ._requests .clear ()
r =alt .post ('/analysis/position',json ={'fen':target_fen })
check (r .status_code ==409 ,f'A5: conta alternativa bloqueada mesmo fora das 200 recentes (veio {r .status_code })')

# --- A6: rating negativo não persiste na calibração 2 ----------------------
from core .rating import compute_update # noqa: E402
res =compute_update (-500 ,0 ,0 ,500 ,0.0 )
check (res ['new_rating']>0 ,f"A6: rating -500 saneado (veio {res ['new_rating']})")

# --- B1: código de convite legado minúsculo entra --------------------------
lider =client ();register (lider ,'lider87')
conv =client ();register (conv ,'conv87')
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins=5000 WHERE username='lider87'")
limiter ._requests .clear ()
club_id =lider .post ('/clubs/create',json ={'name':'Clube B87','badge_id':2 }).get_json ()['club_id']
with get_db ()as conn :
    conn .execute ("UPDATE clubs SET invite_code='abc123def4' WHERE id=?",(club_id ,))
limiter ._requests .clear ()
r =conv .post ('/clubs/join-by-code',json ={'code':'abc123def4'})
check (r .status_code ==200 ,f'B1: código legado minúsculo aceito (veio {r .status_code })')

# --- B2: cargo corrompido não derruba kick/role/mute -----------------------
with get_db ()as conn :
    conn .execute ("UPDATE club_members SET role='superadmin' WHERE club_id=? AND username='lider87'",(club_id ,))
    conn .execute ("INSERT OR IGNORE INTO club_members (club_id, username, role) VALUES (?, 'conv87', 'superadmin')",(club_id ,))
limiter ._requests .clear ()
r =lider .post (f'/clubs/{club_id }/members/kick',json ={'username':'conv87'})
check (r .status_code !=500 ,f'B2: kick com cargo corrompido sem 500 (veio {r .status_code })')
r =lider .post (f'/clubs/{club_id }/members/role',json ={'username':'conv87','role':'member'})
check (r .status_code !=500 ,f'B2: role com cargo corrompido sem 500 (veio {r .status_code })')
r =lider .post (f'/clubs/{club_id }/members/mute',json ={'username':'conv87','hours':1 })
check (r .status_code !=500 ,f'B2: mute com cargo corrompido sem 500 (veio {r .status_code })')
with get_db ()as conn :
    conn .execute ("UPDATE club_members SET role='member' WHERE club_id=? AND username='conv87'",(club_id ,))

    # --- B3: is_member pela consulta do membro ----------------------------------
check ('is_member = member_row is not None'in social_py ,'B3: is_member vem de member_row')

# --- B4: render sem partidas responde winner real (null/cancelled) ---------
with get_db ()as conn :
    conn .execute ("UPDATE club_members SET role='leader' WHERE club_id=? AND username='lider87'",(club_id ,))
rival =client ();register (rival ,'rival87')
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins=5000 WHERE username='rival87'")
limiter ._requests .clear ()
club_b =rival .post ('/clubs/create',json ={'name':'Clube Rival 87','badge_id':3 }).get_json ()['club_id']
limiter ._requests .clear ()
war =lider .post (f'/clubs/{club_id }/wars',json ={'opponent_club_id':club_b ,'duration_hours':24 })
war_id =war .get_json ()['war_id']
limiter ._requests .clear ()
check (rival .post (f'/clubs/{club_b }/wars/{war_id }/respond',json ={'accept':True }).status_code ==200 ,'B4 setup: rival aceita a guerra')
limiter ._requests .clear ()
r =lider .post (f'/clubs/{club_id }/wars/{war_id }/surrender',json ={})
data =r .get_json ()or {}
check (r .status_code ==200 and data .get ('winner_club_id')is None and data .get ('war_status')=='cancelled',
f'B4: render sem jogos responde null/cancelled (veio {data })')

# --- B5: ranking ordena pelo valor saneado ---------------------------------
r1 =client ();register (r1 ,'rank87a')
r2 =client ();register (r2 ,'rank87b')
with get_db ()as conn :
    conn .execute ("UPDATE users SET rating=3000 WHERE username='rank87a'")
    conn .execute ("UPDATE users SET rating='zzz' WHERE username='rank87b'")
limiter ._requests .clear ()
r =r1 .get ('/ranking/online?username=rank87a')
ranking =(r .get_json ()or {}).get ('ranking',[])
names =[x ['username']for x in ranking ]
check (names and names [0 ]=='rank87a',f'B5: rating texto não lidera o ranking (topo: {names [:2 ]})')

# --- C1: revogação entre autenticar e emitir mata o token novo -------------
from core .auth_sessions import (# noqa: E402
authenticate_remember_token ,authenticate_remember_token_with_version ,
establish_authenticated_session ,issue_remember_token ,
)
from flask import g as _g # noqa: E402
with app .test_request_context ():
    old_token =issue_remember_token ('audit87a')
    auth =authenticate_remember_token_with_version (old_token )
    with get_db ()as conn :
        conn .execute ("UPDATE users SET auth_version = COALESCE(auth_version,1)+1 WHERE username='audit87a'")
    establish_authenticated_session (auth [0 ],expected_auth_version =auth [1 ])
    raced_token =_g .pending_remember_token 
check (authenticate_remember_token (raced_token )is None ,'C1: token emitido após revogação morre na revalidação')
with app .test_request_context ():
    good_token =issue_remember_token ('audit87a')
    auth =authenticate_remember_token_with_version (good_token )
    establish_authenticated_session (auth [0 ],expected_auth_version =auth [1 ])
    fresh_token =_g .pending_remember_token 
check (authenticate_remember_token (fresh_token )=='audit87a','C1: restauração normal segue funcionando')

# --- C2: logout derruba o predecessor em graça ------------------------------
c_main =client ()
_reg =register (c_main ,'audit87c2')
t1 =next ((ck .split ('=',1 )[1 ].split (';',1 )[0 ]for ck in _reg .headers .getlist ('Set-Cookie')
if ck .startswith ('capybara_remember=')),None )
check (bool (t1 ),'C2 setup: cookie remember emitido no registro')
c_restore =client ()
c_restore .set_cookie ('capybara_remember',t1 )
r =c_restore .get ('/auth/me')
check (r .status_code ==200 ,'C2 setup: restauração com T1 funciona')
limiter ._requests .clear ()
c_restore .post ('/logout',json ={})
c_after =client ()
c_after .set_cookie ('capybara_remember',t1 )
r =c_after .get ('/auth/me')
check (r .status_code ==401 ,f'C2: predecessor não restaura após logout (veio {r .status_code })')

# --- C3: conta Google exige auth fresca no delete ---------------------------
c3 =client ()
_reg3 =register (c3 ,'audit87c3')
t_c3 =next ((ck .split ('=',1 )[1 ].split (';',1 )[0 ]for ck in _reg3 .headers .getlist ('Set-Cookie')
if ck .startswith ('capybara_remember=')),None )
with get_db ()as conn :
    conn .execute ("UPDATE users SET google_sub='g87' WHERE username='audit87c3'")
c3_remember =client ()
c3_remember .set_cookie ('capybara_remember',t_c3 )
r =c3_remember .get ('/auth/me')
check (r .status_code ==200 ,'C3 setup: remember restaura a sessão')
limiter ._requests .clear ()
r =c3_remember .post ('/account/delete',json ={'confirmation':'audit87c3'})
check (r .status_code ==403 ,f'C3: delete só com remember é recusado (veio {r .status_code })')
c3_fresh =client ()
r =c3_fresh .post ('/login',json ={'username':'audit87c3','password':PASSWORD })
check (r .status_code ==200 ,'C3 setup: login fresco ok')
limiter ._requests .clear ()
r =c3_fresh .post ('/account/delete',json ={'confirmation':'audit87c3'})
check (r .status_code ==200 ,f'C3: delete com login fresco funciona (veio {r .status_code })')

# --- C4: strip de metadados PNG/WebP ---------------------------------------
from blueprints .user import _strip_png_metadata ,_strip_webp_metadata # noqa: E402
import struct as _struct # noqa: E402

def _png_chunk (ctype ,data ):
    crc =__import__ ('zlib').crc32 (ctype +data )
    return _struct .pack ('>I',len (data ))+ctype +data +_struct .pack ('>I',crc &0xffffffff )

png =(b'\x89PNG\r\n\x1a\n'+_png_chunk (b'IHDR',b'\x00'*13 )
+_png_chunk (b'eXIf',b'GPSMARKER87')+_png_chunk (b'tEXt',b'GPSMARKER87')
+_png_chunk (b'IEND',b''))
clean_png =_strip_png_metadata (png )
check (b'GPSMARKER87'not in clean_png and clean_png .startswith (b'\x89PNG')and b'IHDR'in clean_png ,
'C4: PNG sem eXIf/tEXt')
webp_chunk =b'EXIF'+_struct .pack ('<I',11 )+b'GPSMARKER87'+b'\x00'
webp_body =b'WEBP'+b'VP8 '+_struct .pack ('<I',4 )+b'\x00'*4 +webp_chunk 
webp =b'RIFF'+_struct .pack ('<I',len (webp_body ))+webp_body 
clean_webp =_strip_webp_metadata (webp )
check (b'GPSMARKER87'not in clean_webp and _struct .unpack ('<I',clean_webp [4 :8 ])[0 ]==len (clean_webp )-8 ,
'C4: WebP sem EXIF e com RIFF recalculado')

# --- C5: equip com trava/guarda (estrutural) + fluxo básico ----------------
equip_src =user_py .split ("route('/profile/equip'")[1 ].split ("route('/account/reset'")[0 ]
check ('begin_scoped_transaction'in equip_src and "COALESCE(CAST(inventory AS TEXT), '') = COALESCE(?, '')"in equip_src and 'rowcount != 1'in equip_src ,# Beta 93: guarda COALESCE (inventory NULL casava)
'C5: equip sob trava user:{username} com guarda de inventário')
shopper =client ();register (shopper ,'audit87c5')
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins=5000 WHERE username='audit87c5'")
limiter ._requests .clear ()
buy =shopper .post ('/purchase',json ={'item':'frame_oak'})
limiter ._requests .clear ()
eq =shopper .post ('/profile/equip',json ={'item':'frame_oak'})
check (buy .status_code ==200 and eq .status_code ==200 and (eq .get_json ()or {}).get ('active_frame')=='frame_oak',
f'C5: fluxo normal de equip funciona (buy={buy .status_code } equip={eq .status_code })')

# --- C6: csrf_token do corpo do login é o da sessão nova --------------------
c6 =client ()
r =c6 .post ('/register',json ={'username':'audit87c6','password':PASSWORD })
limiter ._requests .clear ()
r =c6 .post ('/login',json ={'username':'audit87c6','password':PASSWORD })
body_token =(r .get_json ()or {}).get ('csrf_token')
header_token =r .headers .get ('X-CSRF-Token')
check (not body_token and header_token ,# Beta 136 (500#42): csrf so meta/header
'C6: csrf fora do corpo, header presente (Beta 136)')
limiter ._requests .clear ()
r =c6 .post ('/profile/bio',json ={'bio':'oi87'},headers ={'X-CSRF-Token':header_token })
check (r .status_code ==200 ,f'C6: escrita com token do header funciona (veio {r .status_code })')

# --- C7: display name reservado / username alheio ---------------------------
c7 =client ();register (c7 ,'audit87c7')
limiter ._requests .clear ()
r =c7 .post ('/profile/name',json ={'display_name':'admin'})
check (r .status_code ==400 ,f'C7: display_name reservado recusado (veio {r .status_code })')
limiter ._requests .clear ()
r =c7 .post ('/profile/name',json ={'display_name':'audit87a'})
check (r .status_code ==400 ,f'C7: display_name = username alheio recusado (veio {r .status_code })')

# --- C8: bgm_choice corrompido saneado --------------------------------------
with get_db ()as conn :
    conn .execute ("UPDATE users SET bgm_choice='abc' WHERE username='audit87c7'")
limiter ._requests .clear ()
r =c7 .get ('/auth/me')
check ('bgm_choice'not in (r .get_json ()or {}),'C8: bgm_choice fora do /auth/me (musica removida)')

# --- C9: ranking clássico pelo valor saneado --------------------------------
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins=5000 WHERE username IN ('rank87a','rank87b')")
for uname ,rating in (('rank87a',3000 ),('rank87b',"'abc'")):
    with get_db ()as conn :
        conn .execute ("INSERT OR IGNORE INTO classic_profiles (username, mode, rating) VALUES (?, 'blitz', ?)",(uname ,rating ))
        conn .execute ("UPDATE classic_profiles SET rating=? WHERE username=? AND mode='blitz'",(rating ,uname ))
limiter ._requests .clear ()
r =r1 .get ('/classic/ranking?mode=blitz')
players =(r .get_json ()or {}).get ('players',[])
check (players and players [0 ]['name']=='rank87a',f'C9: topo do clássico é o rating real (veio {players [:1 ]})')

# --- D1: pool do Stockfish não vaza slot quando o shutdown falha -----------
import core .engine as engine_mod # noqa: E402

class _FakeEngine :
    def configure (self ,_cfg ):
        pass 

slots_before =engine_mod ._engine_slots ._value 
created_before =engine_mod ._engine_pool_created 
orig_create ,orig_shutdown =engine_mod ._create_pooled_engine ,engine_mod ._shutdown_simple_engine 
engine_mod ._create_pooled_engine =lambda timeout :_FakeEngine ()
def _boom (_engine ):
    raise RuntimeError ('shutdown falhou')
engine_mod ._shutdown_simple_engine =_boom 
try :
    try :
        with engine_mod .stockfish_engine ():
            raise ValueError ('erro do corpo')
    except ValueError :
        body_error_propagated =True 
    except RuntimeError :
        body_error_propagated =False 
finally :
    engine_mod ._create_pooled_engine =orig_create 
    engine_mod ._shutdown_simple_engine =orig_shutdown 
check (body_error_propagated ,'D1: exceção do corpo propaga (não a do shutdown)')
check (engine_mod ._engine_slots ._value ==slots_before and engine_mod ._engine_pool_created ==created_before ,
'D1: slot e contador liberados mesmo com shutdown falhando')

# --- D2: categorize_time_control tolera lixo --------------------------------
check (engine_mod .categorize_time_control ('abc',0 )=='bullet'
and engine_mod .categorize_time_control (None ,0 )=='bullet'
and engine_mod .categorize_time_control (180 ,'x')=='blitz',
'D2: time control corrompido categoriza sem TypeError')

# --- D3: ramo raso do bot filtra lance ilegal -------------------------------
import random as _random # noqa: E402

class _FakeShallow :
    def analyse (self ,board ,_limit ,multipv =1 ):
        return [{'pv':[chess .Move .from_uci ('e2e5')]}]

_orig_random =_random .random 
_random .random =lambda :0.99 
try :
    move_uci =engine_mod ._pick_bot_move (_FakeShallow (),chess .Board (),500 ,{},100 )
finally :
    _random .random =_orig_random 
check (chess .Move .from_uci (move_uci )in chess .Board ().legal_moves ,
f'D3: lance do ramo raso é legal (veio {move_uci })')

# --- D4: CSRF não-ASCII vira 403, não 500 -----------------------------------
c_d4 =client ();register (c_d4 ,'audit87d4')
limiter ._requests .clear ()
try :
    r =c_d4 .post ('/profile/bio',json ={'bio':'x'},headers ={'X-CSRF-Token':'tökén-üñïçødé'})
    csrf_status =r .status_code 
except TypeError :
    csrf_status =500 
check (csrf_status ==403 ,f'D4: token não-ASCII recusado com 403 (veio {csrf_status })')

# --- D5: mate gigante não estoura --------------------------------------------
from core .analysis import expected_white # noqa: E402
try :
    value =expected_white (mate_white =10 **400 )
    ok_d5 =0.0 <=value <=100.0 
except OverflowError :
    ok_d5 =False 
check (ok_d5 ,'D5: mate inteiro gigante não estoura OverflowError')

# --- E1/E2: guardas de sequência no perfil e no clube -----------------------
check ('username !== viewedPlayerName'in html ,'E1: perfil ignora resposta fora de ordem')
check ('clubId !== activeClubId'in html ,'E2: clube ignora resposta fora de ordem')

# --- E3/E4: sequências em busca de usuários e lista de clubes ---------------
check ('userSearchSeq'in html and 'seq !== userSearchSeq'in html ,'E3: busca de usuários com sequência')
check ('clubsListSeq'in html and 'seq !== clubsListSeq'in html ,'E4: lista de clubes com sequência')

# --- E5: inputs limpos antes do envio ---------------------------------------
check ("input.value = '';  // Beta 87 (E5): limpa já"in html ,'E5: chat de amigo limpa antes do fetch')
check ("input.value = '';  // Beta 87 (E5)\n            const messagePath = `/clubs/${safeId(activeClubId)}/message`;"in html
and 'fetch(messagePath, {' in html ,'E5: chat do clube limpa antes do fetch (origem capturada Ciclo 4)')
check ('club-war-chat-input'in html and "input.value = '';  // Beta 87 (E5): limpa já (antes nunca limpava)"in html ,
'E5: chat da guerra limpa antes do envio')

# --- E6: agendador de música reancora ---------------------------------------
check ('nextBarTime = audioContext.currentTime + 0.1'in html ,'E6: música reancora ao voltar da aba')

# --- E7: textos localizados --------------------------------------------------
check ("localizeStaticPhrase('Carregando clubes...')"in html ,'E7: Carregando clubes localizado')
check ("localizeStaticPhrase('Resgatar')"in html and "localizeStaticPhrase('moedas')"in html ,'E7: Resgatar/moedas localizados')
check ("localizeStaticPhrase('Online')"in html ,'E7: Online/Offline localizados na busca')

print ()
if errors :
    print ('FALHAS (%d):'%len (errors ))
    for label in errors :
        print (' -',label )
    sys .exit (1 )
print ('Beta 87: todas as verificações passaram.')
