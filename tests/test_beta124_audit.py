"""Beta 124 (revisao continua 15 min): fila da Beta 123.

- Revanche Bermuda: decisao por HMAC (sem dict de sessao com teto de
  20 que expulsava e rerrolava) e status/classic_mode desconhecidos
  recusam (antes 'xyz' passava como encerrada). Fecha 300#143.
- Notificacoes: rematch pendente/respondido com data futura nao
  esconde o legitimo no LIMIT 50 (janela bilateral + expiracao).
- ensure_classic_profile repara bot faltante mesmo com contagem de
  linhas >=700 inflada; copia/bonus sem duplicacao (300#126, #180).
- Presenca gemea TEXT+BLOB nao duplica ranking/busca/clube; perfil
  classico gemeo nao duplica jogador no ranking Bermuda.

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta125.db python3 tests/test_beta125_audit.py
"""
import os ,sys 
sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .dirname (os .path .abspath (__file__ )))
ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
errors =[]
def check (c ,l ):
    print (('ok   'if c else 'FALHA'),l )
    if not c :errors .append (l )
def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as f :
        return f .read ()

tpl =read ('templates','index.html','index.html')
# re-travado ciclo 3: import _versao antes do primeiro uso (NameError)
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'shell-{SW_V}'in read ('static','sw.js')and f'?v={ASSET_V}'in tpl ,'SW/assets beta125')
check ('body.beta-focus #connection-toast'in tpl ,'regra CSS do Gabriel preservada')
check ('classic_rematch_decisions'not in read ('blueprints','user.py'),
'rematch sem dict de sessao rerrolavel')
check ('assert len(CLASSIC_LEGEND_COUNTRIES)'in read ('core','bot_identity.py'),
'asserts das listas paralelas (300#180)')

import xadrez 
from _csrf_client import install 
from core .db import get_db 
from core .security import limiter 
app =install (xadrez .app );app .testing =True 
START ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'

def client (u ):
    c =app .test_client ();c .get ('/auth/config');limiter ._requests .clear ()
    r =c .post ('/register',json ={'username':u ,'password':'Trilha!987'})
    assert r .status_code ==200 ,(u ,r .status_code ,r .get_json ())
    limiter ._requests .clear ();return c 

ana =client ('b124_ana');bia =client ('b124_bia')

def game (c ,gid ,status ='resigned',classic ='blitz'):
    c .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,"
    "status,fen,history,turn,classic_mode) VALUES "
    "(?,'b124_ana','Bot:1','b124_ana','bot',?,?,'[]','w',?)",
    (gid ,status ,START ,classic ))

    # 1. Status/classic corrompidos nao liberam revanche; decisao estavel
    #    mesmo apos muitas outras (sem expulsao de dict) e entre sessoes.
with get_db ()as c :
    game (c ,'b124xyz',status ='xyz')
    game (c ,'b124badmode',classic ='xyz')
    for i in range (30 ):
        game (c ,f'b124r{i }')
limiter ._requests .clear ()
check (ana .post ('/classic/rematch',json ={'game_id':'b124xyz'}).status_code ==400 ,
'status xyz recusa revanche (fail-closed)')
check (ana .post ('/classic/rematch',json ={'game_id':'b124badmode'}).status_code ==400 ,
'classic_mode xyz recusa revanche')
answers ={}
for i in range (30 ):
    limiter ._requests .clear ()
    answers [f'b124r{i }']=ana .post (
    '/classic/rematch',json ={'game_id':f'b124r{i }'}).get_json ()['accepted']
stable =True 
for i in range (30 ):
    limiter ._requests .clear ()
    again =ana .post ('/classic/rematch',
    json ={'game_id':f'b124r{i }'}).get_json ()['accepted']
    stable =stable and again ==answers [f'b124r{i }']
check (stable ,'decisao estavel apos 30 partidas (sem rerrolagem)')
check (any (answers .values ())and not all (answers .values ()),
f'decisao varia por partida, nao e constante ({sum (answers .values ())}/30 aceitas)')

# 2. Rematches futuros nao escondem legitimos nas notificacoes.
with get_db ()as c :
    game (c ,'b124legit')
    legit =c .execute (
    "INSERT INTO rematch_requests (game_id,requester,opponent,status) "
    "VALUES ('b124legit','b124_bia','b124_ana','pending')").lastrowid 
    for i in range (55 ):
        c .execute ("INSERT INTO rematch_requests (game_id,requester,opponent,status,created_at) "
        "VALUES (?,'b124_bia','b124_ana','pending',datetime('now','+10 years'))",
        (f'future{i }',))
    legit_up =c .execute (
    "INSERT INTO rematch_requests (game_id,requester,opponent,status,responded_at) "
    "VALUES ('b124legit','b124_ana','b124_bia','declined',datetime('now','-1 hour'))").lastrowid 
    for i in range (55 ):
        c .execute ("INSERT INTO rematch_requests (game_id,requester,opponent,status,responded_at) "
        "VALUES (?,'b124_ana','b124_bia','accepted',datetime('now','+10 years'))",
        (f'futureup{i }',))
limiter ._requests .clear ()
j =ana .get ('/notifications').get_json ()
check (legit in [x ['id']for x in j ['rematches']],'rematch legitimo visivel')
check (legit_up in [x ['id']for x in j ['rematch_updates']],'update legitimo visivel')
check (all (not str (x ['created_at']).startswith ('203')for x in j ['rematches']),
'nenhum rematch futuro na caixa')

# 3. ensure repara bot faltante com contagem inflada; nao duplica.
from blueprints .user import ensure_classic_profile 
ensure_classic_profile ('b124_ana')
with get_db ()as c :
    c .execute ("DELETE FROM classic_bots WHERE username='b124_ana' AND bot_number=5")
    for n in range (900 ,920 ):
        c .execute ("INSERT OR IGNORE INTO classic_bots (username,bot_number,mode,"
        "name_pt,name_en,name_es,name_fr,rating,style) VALUES "
        "('b124_ana',?,'blitz','x','x','x','x',400,'s')",(n ,))
        # Rating evoluido no blitz deve ser preservado na copia p/ rapid.
    c .execute ("DELETE FROM classic_bots WHERE username='b124_ana' AND bot_number=6 AND mode='rapid'")
    c .execute ("UPDATE classic_bots SET rating=1234 WHERE username='b124_ana' "
    "AND bot_number=6 AND mode='blitz'")
ensure_classic_profile ('b124_ana')
ensure_classic_profile ('b124_ana')# repetido nao duplica
with get_db ()as c :
    rows =c .execute ("SELECT mode, COUNT(*) FROM classic_bots WHERE username='b124_ana' "
    "AND bot_number=5 GROUP BY mode").fetchall ()
    check (sorted ((r [0 ],r [1 ])for r in rows )==
    [('blitz',1 ),('bullet',1 ),('rapid',1 )],
    f'bot 5 reparado nos 3 modos sem duplicar ({rows })')
    rapid6 =c .execute ("SELECT rating FROM classic_bots WHERE username='b124_ana' "
    "AND bot_number=6 AND mode='rapid'").fetchall ()
    check (len (rapid6 )==1 and rapid6 [0 ][0 ]==1234 ,
    f'copia preserva rating evoluido do blitz ({rapid6 })')

    # 4. Presenca gemea TEXT+BLOB nao duplica ranking/busca; perfil gemeo
    #    nao duplica jogador no ranking Bermuda.
with get_db ()as c :
    c .execute ("INSERT OR REPLACE INTO user_presence (username,last_seen_at) "
    "VALUES ('b124_ana',CURRENT_TIMESTAMP)")
    c .execute ("INSERT INTO user_presence (username,last_seen_at) "
    "VALUES (CAST('b124_ana' AS BLOB),CURRENT_TIMESTAMP)")
    c .execute ("INSERT OR IGNORE INTO classic_profiles (username,mode,rating) "
    "VALUES (CAST('b124_ana' AS BLOB),'blitz',400)")
limiter ._requests .clear ()
names =[x ['username']for x in ana .get ('/ranking/online').get_json ()['ranking']]
check (names .count ('b124_ana')==1 ,f'ranking sem duplicar presenca gemea ({names })')
limiter ._requests .clear ()
found =bia .get ('/users/search?query=b124_ana').get_json ()['users']
check (len (found )==1 and found [0 ]['online']is True ,
f'busca sem duplicar e online ({found })')
limiter ._requests .clear ()
players =[p ['name']for p in ana .get ('/classic/ranking?mode=blitz').get_json ()['players']]
check (players .count ('b124_ana')==1 ,f'ranking Bermuda sem gemea ({players })')

# 4b. Selo/partida de amigo com data futura nao escondem o legitimo.
with get_db ()as c :
    c .execute ("UPDATE users SET show_seal=1 WHERE username='b124_ana'")
    c .execute ("INSERT INTO achievements (username,seal,earned_at) VALUES "
    "('b124_ana','seal_real',datetime('now','-1 day'))")
    c .execute ("INSERT INTO achievements (username,seal,earned_at) VALUES "
    "('b124_ana','seal_futuro',datetime('now','+10 years'))")
    c .execute ("INSERT INTO friend_requests (sender,recipient,status) "
    "VALUES ('b124_ana','b124_bia','accepted')")
    c .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,"
    "status,fen,history,turn,updated_at) VALUES ('b124spect','b124_bia',"
    "'Bot:1','b124_bia','bot','active',?,'[]','w',CURRENT_TIMESTAMP)",(START ,))
    for i in range (25 ):
        c .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,"
        "status,fen,history,turn,updated_at) VALUES (?,'b124_bia','Bot:1',"
        "'b124_bia','bot','active',?,'[]','w',datetime('now','+10 years'))",
        (f'b124fut{i }',START ))
limiter ._requests .clear ()
seals =[x ['seal']for x in ana .get ('/ranking/online').get_json ()['ranking']
if x ['username']=='b124_ana']
check (seals ==['seal_real'],f'selo futuro nao vence o real ({seals })')
limiter ._requests .clear ()
ids =[g ['game_id']for g in ana .get ('/friends/active_games').get_json ()['games']]
check ('b124spect'in ids and len (ids )==1 ,
f'partida legitima de amigo visivel p/ espectador ({ids })')

# 6. Auditoria paralela: guerra/membro/like gemeos e futuros.
import json as _json 
with get_db ()as c :
    club_a =c .execute ("INSERT INTO clubs (name,leader,privacy) VALUES ('Clube A124','b124_ana','public')").lastrowid 
    club_b =c .execute ("INSERT INTO clubs (name,leader,privacy) VALUES ('Clube B124','b124_bia','public')").lastrowid 
    c .execute ("INSERT INTO club_members (club_id,username,role,checkins) VALUES (?,'b124_ana','leader',3)",(club_a ,))
    c .execute ("INSERT INTO club_members (club_id,username,role,checkins) VALUES (?,CAST('b124_ana' AS BLOB),'leader',3)",(club_a ,))
    # Beta 139 (500#303): check-in semanal vem do feed com timestamp
    for _ in range (3 ):
        c .execute ("INSERT INTO club_events (club_id,actor,kind) VALUES (?,'b124_ana','checkin')",(club_a ,))
    c .execute ("INSERT INTO club_members (club_id,username,role) VALUES (?,'b124_bia','leader')",(club_b ,))
    war =c .execute ("INSERT INTO club_wars (club_a,club_b,status,starts_at,ends_at,score_a,score_b,created_by) "
    "VALUES (?,?,'active',datetime('now','-1 day'),datetime('now','+1 day'),1,0,'b124_ana')",
    (club_a ,club_b )).lastrowid 
    c .execute ("INSERT INTO club_war_members (war_id,club_id,username) VALUES (?,?,'b124_ana')",(war ,club_a ))
    c .execute ("INSERT INTO club_war_members (war_id,club_id,username) VALUES (?,?,'b124_bia')",(war ,club_b ))
    hist =_json .dumps (['e2e4']*12 )
    c .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,status,winner,fen,history,turn,updated_at) "
    "VALUES ('b124war1','b124_ana','b124_bia','b124_ana','pvp','checkmate','white',?,?,'b',CURRENT_TIMESTAMP)",
    (START ,hist ))
    c .execute ("INSERT INTO club_war_games (war_id,game_id,points_a,points_b,white_user,black_user,winner) "
    "VALUES (?,CAST('b124war1' AS BLOB),1,0,'b124_ana','b124_bia','white')",(war ,))
    msg =c .execute ("INSERT INTO club_messages (club_id,sender,content) VALUES (?,'b124_ana','oi')",
    (club_a ,)).lastrowid 
    c .execute ("INSERT INTO club_message_reactions (message_id,username) VALUES (?,CAST('b124_ana' AS BLOB))",(msg ,))
    # Desafio legitimo + futuros; historico legitimo + futuros.
    legit_ch =c .execute ("INSERT INTO club_challenges (club_id,creator,time_control,mode,status) "
    "VALUES (?,'b124_ana','180,2','blitz','open')",(club_a ,)).lastrowid 
    for i in range (10 ):
        c .execute ("INSERT INTO club_challenges (club_id,creator,time_control,mode,status,created_at) "
        "VALUES (?,'b124_ana','180,2','blitz','open','2999-01-01 00:00:00')",(club_a ,))
    c .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,status,winner,fen,history,turn,created_at) "
    "VALUES ('b124hist','b124_ana','b124_bia','b124_ana','pvp','resigned','white',?,'[]','b',CURRENT_TIMESTAMP)",(START ,))
    for i in range (25 ):
        c .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,status,winner,fen,history,turn,created_at) "
        "VALUES (?,'b124_ana','b124_bia','b124_ana','pvp','resigned','white',?,'[]','b','2999-01-01 00:00:00')",
        (f'b124histfut{i }',START ))
limiter ._requests .clear ()
detail =ana .get (f'/clubs/{club_a }').get_json ()
check ([m ['username']for m in detail ['members']].count ('b124_ana')==1 ,
'membro gemeo nao duplica na lista')
check (detail ['extra']['members_total']==1 ,
f"members_total sem gemea ({detail ['extra']['members_total']})")
check (detail ['extra']['weekly_report']['checkins']==3 ,
f"checkins nao dobram ({detail ['extra']['weekly_report']['checkins']})")
check (legit_ch in [ch ['id']for ch in detail ['challenges']],
'desafio legitimo visivel entre futuros')
with get_db ()as c :
    n =c .execute ("SELECT COUNT(*) FROM club_war_games WHERE war_id=?",(war ,)).fetchone ()[0 ]
    score =c .execute ("SELECT score_a FROM club_wars WHERE id=?",(war ,)).fetchone ()[0 ]
check (n ==1 and score ==1 ,f'guerra nao pontua gemea 2x (linhas={n }, score_a={score })')
limiter ._requests .clear ()
like =ana .post (f'/clubs/{club_a }/messages/{msg }/like',json ={}).get_json ()
check (like .get ('liked')is False and like .get ('likes')==0 ,
f'like BLOB descurte no 1o clique ({like })')
limiter ._requests .clear ()
prof =ana .get ('/players/b124_ana').get_json ()
hist_ids =[g .get ('id')or g .get ('game_id')for g in prof .get ('history',[])]
check ('b124hist'in hist_ids ,f'historico legitimo na 1a pagina ({hist_ids [:3 ]})')

# 5. HTTP vivo.
limiter ._requests .clear ()
r =ana .get ('/health')
check (r .status_code ==200 and f'{APP_VERSION}'in r .get_data (as_text =True ),
'health beta125')
check (ana .get ('/').status_code ==200 ,'home 200')

print ('ERROS:',errors if errors else 'nenhum')
sys .exit (1 if errors else 0 )
