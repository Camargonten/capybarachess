try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
"""Beta 105 (revisão contínua 15 min): auditoria profunda — rating/liquidação.

Correções provadas aqui (todas reproduzidas antes da correção):
1. MELHORIAS_300 #29: settle com white==black colapsava o dict (1 registro,
   delta +100) e winner fora da whitelist virava derrota dos dois.
   Agora validação na entrada de cada settle_* (sem gravar nada).
2. MELHORIAS_300 #30: ensure_bermuda_profiles criava 3 perfis p/ conta
   inexistente; calibrated em texto ('yes') semeava o perfil com 400
   mesmo com a conta em 2000. Sem conta não cria nada; texto de
   confirmação também vale como calibrado.
3. MELHORIAS_300 #31: describe_ratings inventava 400 fictício p/ perfil
   ausente (com calibrating=False). Sem perfil: my_rating None (o cliente
   cai para o rating da conta) e calibrating=True.
4. MELHORIAS_300 #32: get_rating_summary sem ORDER BY (linha arbitrária
   com online+bermuda), delta gravado divergente e kind/mode/phase crus
   (BLOB derrubava o json.dumps). Agora ORDER BY created_at DESC, kind;
   delta recalculado (new-old); campos decodificados.
5. MELHORIAS_300 #19: loop otimista esgotado sem registro sumia em
   silêncio (rating_change=0 como sucesso). Agora aviso no log quando a
   conta/perfil segue viva sem registro (conta apagada não é erro).
6. MELHORIAS_300 #20: _persisted_503 hardcodava draw_claimable=False —
   com tripla repetição no tabuleiro gravado o cliente recebia "não
   reivindicável". Agora calcula o empate real (mesma conta do /move).
7. MELHORIAS_300 #24: rating de bot clássico do banco sem faixa —
   10^9 entrava na partida, na exibição, nas missões wins_2000 e na
   liquidação Bermuda do bot. clamp_bot_rating (200–3000) no create, na
   liquidação do bot, nas missões e na exibição.
8. MELHORIAS_300 #25: missões de bot gravadas para convidado (101 linhas
   p/ Convidado_...) e claim consumido antes de validar o jogador
   (bot-vs-bot corrompido queimava o claim). Validação do jogador antes
   do claim; convidado/bot nem inserem linhas de missão.
9. MELHORIAS_300 #26: claims de liquidação queimavam antes de validar
   rated/classic_mode — amistosa sem modo perdia a liquidação para
   sempre se virasse ranqueada. Claim só depois da decisão.
10. MELHORIAS_300 #18: anti-oráculo TOCTOU — partida ranqueada criada
    DURANTE a análise recebia o resultado (200). Rechecagem após o motor
    responder; se bloquear, 409 sem entregar o resultado.

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta108.db python3 tests/test_beta108_audit.py
"""
import json 
import os ,sys ,time 
sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .dirname (os .path .abspath (__file__ )))
import xadrez 
from _csrf_client import install as _install 
from core .db import get_db 
from core .security import limiter 
import blueprints .game as game_mod 
from core .engine import EngineBusyError 
import core .analysis as analysis_mod 
from core .constants import CLASSIC_MODES 
from core .rating import (
settle_pvp_ratings ,settle_bermuda_pvp_rating ,settle_bermuda_rating ,
ensure_bermuda_profiles ,describe_ratings ,get_rating_summary ,
clamp_bot_rating ,_settle_bermuda_bot_rating ,
)

app =_install (xadrez .app );errors =[];PASSWORD ='Capy!9876'
START ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
def check (c ,l ):
    print (('ok   'if c else 'FALHA'),l )
    if not c :errors .append (l )
def read (*p ):
    return open (os .path .join (os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))),*p ),encoding ='utf-8').read ()
def reg (name ,google =False ):
    limiter ._requests .clear ();c =app .test_client ()
    r =c .post ('/register',json ={'username':name ,'password':PASSWORD })
    assert r .status_code ==200 ,(r .status_code ,r .get_json ())
    if google :
        with get_db ()as conn :
            conn .execute ("UPDATE users SET google_sub = ? WHERE username = ?",(f'g-{name }',name ))
    limiter ._requests .clear ();return c 
def abort_all (name ):
    with get_db ()as conn :
        conn .execute ("UPDATE games SET status = 'aborted' WHERE white_user = ? OR black_user = ?",(name ,name ))
def nrows (sql ,args =()):
    with get_db ()as conn :
        return conn .execute (sql ,args ).fetchone ()[0 ]

alice =reg ('alice105',google =True );bob =reg ('bob105',google =True )
carol =reg ('carol105');dave =reg ('dave105')

# --- 1) #29: settle inválido não grava nada ---------------------------------
with get_db ()as conn :
    settle_pvp_ratings (conn ,'g29a','alice105','alice105','white')
    settle_pvp_ratings (conn ,'g29b','alice105','bob105','banana')
    settle_bermuda_pvp_rating (conn ,'g29c','blitz','alice105','alice105','white',CLASSIC_MODES )
    settle_bermuda_rating (conn ,'g29d','bot','blitz',1 ,500 ,'alice105','Bot: X','banana',CLASSIC_MODES )
check (nrows ("SELECT COUNT(*) FROM game_rating_results WHERE game_id IN ('g29a','g29b','g29c','g29d')")==0 ,
'#29 white==black / winner inválido não gravam rating (0 registros)')
with get_db ()as conn :
    conn .execute ("INSERT OR IGNORE INTO games (id,white_user,black_user,creator_user) "
    "VALUES (?,?,?,?)",('g29e','alice105','bob105','alice105'))# Beta 123: settle exige partida real
    settle_pvp_ratings (conn ,'g29e','alice105','bob105','white')
check (nrows ("SELECT COUNT(*) FROM game_rating_results WHERE game_id='g29e'")==2 ,
'#29 controle: partida válida segue liquidando os dois (2 registros)')

# --- 2) #30: ensure sem conta / calibrated texto -----------------------------
with get_db ()as conn :
    ensure_bermuda_profiles (conn ,'ghost105',CLASSIC_MODES )
check (nrows ("SELECT COUNT(*) FROM classic_profiles WHERE username='ghost105'")==0 ,
'#30 conta inexistente não ganha perfis Bermuda (0 perfis)')
with get_db ()as conn :
    conn .execute ("UPDATE users SET rating=2000, calibrated='yes' WHERE username='carol105'")
    ensure_bermuda_profiles (conn ,'carol105',CLASSIC_MODES )
    seed =conn .execute ("SELECT rating FROM classic_profiles WHERE username='carol105' AND mode='blitz'").fetchone ()[0 ]
check (seed ==2000 ,f'#30 calibrated em texto semeia com o rating da conta (veio {seed })')

# --- 3) #31: describe sem perfil não inventa 400 ----------------------------
with get_db ()as conn :
    desc =describe_ratings (conn ,'bot','blitz',1 ,1500 ,'dave105','Bot: X','dave105')
check (desc .get ('my_rating')is None and desc .get ('calibrating')is True ,
f"#31 sem perfil: my_rating None e calibrating True (veio {desc })")
with get_db ()as conn :
    ensure_bermuda_profiles (conn ,'dave105',CLASSIC_MODES )
    desc2 =describe_ratings (conn ,'bot','blitz',1 ,1500 ,'dave105','Bot: X','dave105')
check (desc2 .get ('my_rating')==400 and desc2 .get ('calibrating')is True ,
f'#31 controle: com perfil, my_rating 400 e calibrating True (veio {desc2 })')
check (json .dumps (desc )is not None ,'#31 resumo sem perfil serializa em JSON')

# --- 4) #32: resumo ordenado, delta recalculado, campos decodificados -------
with get_db ()as conn :
    conn .execute ("INSERT INTO game_rating_results (game_id, username, kind, mode, old_rating, new_rating, delta, phase, step, total, created_at) VALUES ('g32','alice105','online','',400,450,999,'fide',0,0,'2026-01-01 00:00:00')")
    conn .execute ("INSERT INTO game_rating_results (game_id, username, kind, mode, old_rating, new_rating, delta, phase, step, total, created_at) VALUES ('g32','alice105','bermuda','blitz',400,380,-20,'calib2',1,10,'2026-01-02 00:00:00')")
    s_new =get_rating_summary (conn ,'g32','alice105')
    s_pref =get_rating_summary (conn ,'g32','alice105',prefer_kind ='online')
check (s_new ['kind']=='bermuda'and s_new ['delta']==-20 ,
f"#32 sem prefer: linha mais recente (bermuda, delta -20, veio {s_new ['kind']}/{s_new ['delta']})")
check (s_pref ['kind']=='online'and s_pref ['delta']==50 ,
f"#32 prefer online: delta recalculado 50, não o 999 gravado (veio {s_pref ['delta']})")
with get_db ()as conn :
    conn .execute ("INSERT INTO game_rating_results (game_id, username, kind, mode, old_rating, new_rating, delta, phase, step, total) VALUES ('g32b','alice105',?,'blitz',400,420,20,'fide',0,0)",(memoryview (b'online'),))
    s_blob =get_rating_summary (conn ,'g32b','alice105')
try :
    json .dumps (s_blob )
    blob_ok =s_blob ['kind']=='online'and isinstance (s_blob ['mode'],str )and isinstance (s_blob ['phase'],str )
except (TypeError ,ValueError ):
    blob_ok =False 
check (blob_ok ,f'#32 kind/mode/phase em BLOB decodificam e serializam (veio {s_blob })')

# --- 5) #19: linha apagada não derruba nem registra em silêncio ------------
with get_db ()as conn :
    conn .execute ("DELETE FROM users WHERE username='bob105'")
    conn .execute ("INSERT OR IGNORE INTO games (id,white_user,black_user,creator_user) "
    "VALUES (?,?,?,?)",('g19','alice105','bob105','alice105'))# Beta 123: settle exige partida real
    settle_pvp_ratings (conn ,'g19','alice105','bob105','white')
    gone_rows =conn .execute ("SELECT COUNT(*) FROM game_rating_results WHERE game_id='g19'").fetchone ()[0 ]
check (gone_rows ==0 ,'#19 conta apagada no meio: sem registro e sem exceção')
rating_src =read ('core','rating.py')
check (rating_src .count ('logger.warning("liquidação')+rating_src .count ('logger.warning("calibração')>=3 ,
'#19 esgotamento do loop otimista vira aviso no log (online/bermuda/calib1)')
bob =reg ('bob105',google =True )# recria para os testes abaixo

# --- 6) #20: 503 com tripla repetição traz o empate real --------------------
# FEN após 4...Ng8: posição inicial, mas com 8 meios-lances (fullmove 5) —
# o FEN tem de fechar com o histórico, senão o _safe_board cai para o FEN
# sem histórico e a repetição some (dado inconsistente, que o app nunca grava).
FEN_20 ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 8 5'
hist20 =[{"uci":u ,"san":s ,"turn":t }for u ,s ,t in [
('g1f3','Nf3','w'),('g8f6','Nf6','b'),('f3g1','Ng1','w'),('f6g8','Ng8','b'),
('g1f3','Nf3','w'),('g8f6','Nf6','b'),('f3g1','Ng1','w'),('f6g8','Ng8','b')]]
with get_db ()as conn :
    conn .execute ("INSERT INTO games (id,white_user,black_user,creator_user,creator_color,game_type,time_initial,time_increment,white_time,black_time,last_move_time,fen,history,turn,status,bot_number,bot_rating,bot_seal,classic_mode,classic_bot_number,rated,created_at,updated_at) VALUES (?,?,?,?,?,'bot',180,2,180,180,?,?,?,'w','active',1,500,'','',0,0,?,'2026-01-01 00:00:00')",
    ('g20','alice105','Bot: Capivarão','alice105','white',time .time (),FEN_20 ,json .dumps (hist20 ),'2026-01-01 00:00:00'))
orig_strict =game_mod ._bot_move_strict 
def _busy (*a ,**k ):
    raise EngineBusyError ('motor ocupado')
game_mod ._bot_move_strict =_busy 
try :
    limiter ._requests .clear ()
    r =alice .post ('/game/g20/move',json ={'move':'g1f3'})
finally :
    game_mod ._bot_move_strict =orig_strict 
body20 =r .get_json ()or {}
check (r .status_code ==503 and body20 .get ('move_persisted')is True and body20 .get ('draw_claimable')is True 
and body20 .get ('draw_claim_reason')=='Empate reivindicado por tripla repetição de posição.',
f"#20 503 com tripla: draw_claimable True + motivo (status {r .status_code }, claimable {body20 .get ('draw_claimable')})")
abort_all ('alice105')

# --- 7) #24: rating de bot do banco com clamp -------------------------------
check (clamp_bot_rating (10 **9 ,500 )==3000 and clamp_bot_rating (1 ,500 )==200 
and clamp_bot_rating ('abc',500 )==500 ,
'#24 clamp_bot_rating: 10^9->3000, 1->200, texto->500')
with get_db ()as conn :
    conn .execute ("INSERT OR REPLACE INTO classic_bots (username, mode, bot_number, name_pt, name_en, name_es, name_fr, rating, style) VALUES ('alice105','blitz',7,'Clássico 7','Classic 7','Clásico 7','Classique 7',1000000000,'agressivo')")
limiter ._requests .clear ()
r =alice .post ('/game/create',json ={'mode':'bot','color':'white','time_control':'180,2',
'bot_number':7 ,'classic_mode':'blitz','rated':False })
bot_rating_gravado =None 
if r .status_code ==200 :
    with get_db ()as conn :
        bot_rating_gravado =conn .execute ("SELECT bot_rating FROM games WHERE id=?",(r .get_json ()['game_id'],)).fetchone ()[0 ]
check (r .status_code ==200 and bot_rating_gravado ==3000 ,
f'#24 create com classic_bots 10^9 grava bot_rating 3000 (status {r .status_code }, veio {bot_rating_gravado })')
abort_all ('alice105')
with get_db ()as conn :
    conn .execute ("UPDATE classic_bots SET rating=1000000000 WHERE username='alice105' AND mode='blitz' AND bot_number=7")
    _settle_bermuda_bot_rating (conn ,'alice105','blitz',7 ,400 ,1.0 )
    cured =conn .execute ("SELECT rating FROM classic_bots WHERE username='alice105' AND mode='blitz' AND bot_number=7").fetchone ()[0 ]
check (200 <=cured <=3000 ,f'#24 liquidação do bot cura o 10^9 para a faixa (veio {cured })')

# --- 8) #25: convidado sem missões; claim só após validar -------------------
limiter ._requests .clear ()
g2 =app .test_client ()
r =g2 .post ('/game/create',json ={'mode':'bot','color':'white','time_control':'180,2',
'bot_number':1 ,'bot_rating':500 ,'rated':False })
guest_gid =(r .get_json ()or {}).get ('game_id')
r_res =g2 .post (f'/game/{guest_gid }/resign',json ={})if guest_gid else None 
guest_missions =nrows ("SELECT COUNT(*) FROM missions WHERE username LIKE 'Convidado_%'")
check (r_res is not None and r_res .status_code ==200 and guest_missions ==0 ,
f'#25 convidado desiste sem ganhar linhas de missão (resign {None if r_res is None else r_res .status_code }, missões {guest_missions })')
with get_db ()as conn :# Beta 122: missoes exigem partida existente
    conn .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,status,fen,history,turn) "
    "VALUES ('g25b','alice105','Bot: X','alice105','bot','checkmate',"
    "'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1','[]','w')")
with xadrez .app .test_request_context ('/game/g25b/move',method ='POST'):
    with get_db ()as conn :
        out_bad =game_mod .update_bot_missions_for_result (
        conn ,'bot','Bot: X','Bot: Y',500 ,180 ,2 ,'white','checkmate',[])
        claim_bad =conn .execute ("SELECT COUNT(*) FROM game_result_settlements WHERE game_id='g25b' AND kind='bot_missions'").fetchone ()[0 ]
        out_ok =game_mod .update_bot_missions_for_result (
        conn ,'bot','alice105','Bot: X',500 ,180 ,2 ,'white','checkmate',[])
        claim_ok =conn .execute ("SELECT COUNT(*) FROM game_result_settlements WHERE game_id='g25b' AND kind='bot_missions'").fetchone ()[0 ]
check (out_bad ==[]and claim_bad ==0 ,
'#25 bot-vs-bot corrompido não consome o claim de missões')
check (isinstance (out_ok ,list )and claim_ok ==1 ,
'#25 controle: partida válida consome o claim e registra missões')

# --- 9) #26: claim só depois da decisão rated/classic -----------------------
with xadrez .app .test_request_context ('/game/g26/move',method ='POST'):
    with get_db ()as conn :
        conn .execute ("INSERT INTO games (id,white_user,black_user,creator_user,creator_color,game_type,time_initial,time_increment,white_time,black_time,last_move_time,fen,history,turn,status,winner,bot_number,bot_rating,bot_seal,classic_mode,classic_bot_number,rated) VALUES (?,?,?,?,?,'pvp',180,2,180,180,?,?,?,'w','resigned','white',0,500,'','',0,0)",
        ('g26','alice105','bob105','alice105','white',time .time (),START ,'[{"uci":"e2e4"}]'))# Beta 131: resign sem lance nao liquida
        d_friendly =game_mod .update_pvp_game_ratings (conn ,'alice105','bob105','white')
        claim_friendly =conn .execute ("SELECT COUNT(*) FROM game_result_settlements WHERE game_id='g26' AND kind='pvp_rating'").fetchone ()[0 ]
        conn .execute ("UPDATE games SET rated=1 WHERE id='g26'")
        d_rated =game_mod .update_pvp_game_ratings (conn ,'alice105','bob105','white')
        settled =conn .execute ("SELECT COUNT(*) FROM game_rating_results WHERE game_id='g26' AND kind='online'").fetchone ()[0 ]
check (d_friendly ==0 and claim_friendly ==0 ,
'#26 amistosa sem modo não consome o claim pvp_rating')
check (settled ==2 ,
f'#26 depois de virar ranqueada, a liquidação acontece (registros {settled })')
with xadrez .app .test_request_context ('/game/g26b/move',method ='POST'):
    with get_db ()as conn :
    # Beta 155 (300#44): calibracao 1 removida, sem claim proprio.
        c1 ,claim_c1 =(0 ,None ),0 
        c2 =game_mod .update_classic_rating_result (conn ,'bot','',0 ,500 ,'alice105','Bot: X','white')
        claim_c2 =conn .execute ("SELECT COUNT(*) FROM game_result_settlements WHERE game_id='g26b' AND kind='classic_rating'").fetchone ()[0 ]
check (c1 ==(0 ,None )and claim_c1 ==0 and c2 ==0 and claim_c2 ==0 ,
'#26 calibração/classic inválidas não consomem seus claims')

# --- 10) #18: anti-oráculo rechecado após o cálculo -------------------------
FEN_E4 ='rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1'
orig_analyze =analysis_mod .analyze_position 
# Controle com o motor substituído (o motor real pode não responder neste
# ambiente): sem partida ativa, a análise entrega o resultado.
analysis_mod .analyze_position =lambda board :{'best_move':'e7e5','evaluation':20 }
limiter ._requests .clear ()
r =alice .post ('/analysis/position',json ={'fen':FEN_E4 })
check (r .status_code ==200 and (r .get_json ()or {}).get ('success')is True ,
f'#18 controle: sem partida ativa, a análise entrega (status {r .status_code })')
analysis_mod .analyze_position =orig_analyze 
def _fake_analyze (board ):
    with get_db ()as conn :
        conn .execute ("INSERT INTO games (id,white_user,black_user,creator_user,creator_color,game_type,time_initial,time_increment,white_time,black_time,last_move_time,fen,history,turn,status,bot_number,bot_rating,bot_seal,classic_mode,classic_bot_number,rated,created_at,updated_at) VALUES (?,?,?,?,?,'pvp',180,2,180,180,?,?,'[]','b','active',0,500,'','',0,1,?,'2026-01-01 00:00:00')",
        ('g18','alice105','bob105','alice105','white',time .time (),FEN_E4 ,'2026-01-01 00:00:00'))
    return {'best_move':'e7e5','evaluation':20 }
analysis_mod .analyze_position =_fake_analyze 
try :
    limiter ._requests .clear ()
    r =alice .post ('/analysis/position',json ={'fen':FEN_E4 })
finally :
    analysis_mod .analyze_position =orig_analyze 
check (r .status_code ==409 and 'success'not in (r .get_json ()or {}),
f'#18 partida criada durante a análise: 409 sem entregar o resultado (veio {r .status_code })')
abort_all ('alice105');abort_all ('bob105')

# --- 11) versão beta108 -------------------------------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'?v={ASSET_V}'in read ('static','sw.js'),'precache do SW em beta108')
html =read ('templates','index.html','index.html')
check (f'?v={ASSET_V}'in html ,f'assets ?v={ASSET_V}')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'cache do SW v105')

print ()
print ('FALHAS:',errors if errors else 'nenhuma')
sys .exit (1 if errors else 0 )
