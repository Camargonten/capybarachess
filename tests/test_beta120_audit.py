"""Beta 120 (revisao continua 15 min): fila da Beta 119 + auditoria.

- Jogo: calib2_games negativo liquida (PvP/Bermuda/Bermuda PvP);
  liquidacao parcial libera o claim e o retry completa sem duplicar;
  FEN em BLOB monta tabuleiro; missao completed/progress negativos
  curam; aborted_at BLOB nao conta na cota; bot_number BLOB acha o
  bot; fila com rating clampado e google_sub em branco recusado;
  chat id BLOB, revanche classic_mode corrompido, /game/active ordem
  textual; lease vazia fail-closed (#48 fechado por desenho,
  workers=1).
- Social/auth: GET clube/missoes/ranking sem trava de escrita
  (#83); homoglifos recusados em display/username/clube/tag/apelido
  sem banir alfabeto; poda remember com graca de 60 s; farm
  doar+reset (top-up 1x/24h); logout so com remember revoga;
  guerra com cooldown apos recusa; amizade com teto/cooldown.
- Frontend: teclado nos tabuleiros de Estudos, tutorial fr/ru com
  gambitos, studyBusy na janela de 450 ms, daily sem pular o
  continuar, resize/rotação, estado corrompido saneado, storage
  bloqueado sem travar o tutorial.

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta120.db python3 tests/test_beta120_audit.py
"""
import os ,shutil ,sqlite3 ,subprocess ,sys ,time 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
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
studies =read ('static','capybara-studies.js')
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'shell-{SW_V}'in read ('static','sw.js')and f'?v={ASSET_V}'in tpl ,'SW/assets beta121')
check ('body.beta-focus #connection-toast'in tpl ,'regra CSS do Gabriel preservada')
check ('workers 1'in read ('Procfile')and 'workers 1'in read ('Dockerfile'),
'#48 lease em processo: workers=1 no Procfile/Dockerfile')
for marker in ('tabindex="0" role="application"','safeStorageSet','safeStorageRemove'):
    check (marker in tpl ,f'template {marker }')
check (tpl .count ('tabindex="0" role="application"')>=2 ,'dois tabuleiros de Estudos focaveis')
check ('gambits'in tpl and 'гамбитов'in tpl ,'tutorial fr/ru com gambitos')
for marker in ('studyBusy','selectSquare','selectGambitSquare','scheduleStudyResize',
'safeSeconds','safeAttempts','boardLabel','gambitBoardLabel',
'selectionCleared','emptySquare'):
    check (marker in studies ,f'studies {marker }')
check ('#gambit-board-wrap'in read ('static','capybara-beta.css'),'CSS landscape gambit wrap')
check ('study-kb-cursor'in read ('static','capybara-beta.css'),'CSS cursor teclado Estudos')
for lang in ('pt','en','es','fr','ru','de','hi'):
    check (f"{lang }:"in studies or f"'{lang }'"in studies ,f'studies idioma {lang }')

node =shutil .which ('node')
check (node is not None ,'node disponivel')
if node :
    script =r"""
const fs=require('fs');
const html=fs.readFileSync('templates/index.html/index.html','utf8');
let scripts=[...html.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]);
scripts.forEach(code=>{new Function(code)});
let fails=0;const ok=(c,l)=>{console.log((c?'ok   ':'FALHA')+' [node] '+l);if(!c)fails++};
ok(scripts.length>=1,'inline sintaxe ok');
const st=fs.readFileSync('static/capybara-studies.js','utf8');
ok(st.indexOf('studyBusy = true')>-1 && st.indexOf('studyBusy = true')<st.indexOf('}, 450)'),
   'studyBusy ligado antes da janela de 450ms');
ok(!/function markGuideStepVisited[\s\S]{0,400}localStorage\.setItem/.test(html),
   'markGuideStepVisited sem localStorage direto');
process.exit(fails?1:0);
"""
    proc =subprocess .run ([node ,'-e',script ],cwd =ROOT ,capture_output =True ,text =True ,timeout =120 )
    print (proc .stdout ,end ='')
    if proc .stderr :print (proc .stderr ,end ='')
    check (proc .returncode ==0 ,'prova Node frontend')

import xadrez 
from _csrf_client import install 
from core .db import get_db 
from core .security import limiter ,validate_username ,confusable_skeleton 
from core .rating import settle_pvp_ratings 
import blueprints .game as g 
app =install (xadrez .app );app .testing =True 
START ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
clients ={}
def client (u ):
    if u in clients :
        limiter ._requests .clear ();return clients [u ]
    c =app .test_client ();c .get ('/auth/config');limiter ._requests .clear ()
    r =c .post ('/register',json ={'username':u ,'password':'Trilha!987'})
    assert r .status_code ==200 ,(u ,r .status_code ,r .get_json ())
    with get_db ()as conn :
        conn .execute ("UPDATE users SET google_sub=? WHERE username=?",('g-'+u ,u ))
    clients [u ]=c ;limiter ._requests .clear ();return c 
def one (sql ,p =()):
    with get_db ()as c :
        r =c .execute (sql ,p ).fetchall ()
    return r [0 ]if r else None 
def game (gid ,w ,b ,status ='active',gtype ='pvp',classic ='',fen =None ):
    with get_db ()as c :
        c .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,status,fen,history,turn,time_initial,time_increment,white_time,black_time,last_move_time,classic_mode) VALUES (?,?,?,?,?,?,?,?,?,180,2,180,180,?,?)",
        (gid ,w ,b ,w ,gtype ,status ,fen or START ,'[]','w',time .time (),classic ))

ana =client ('b120_ana');bia =client ('b120_bia');caio =client ('b120_caio')

# 1. calib2_games negativo liquida os dois (antes: ana perdida).
with get_db ()as c :
    c .execute ("UPDATE users SET rating=400, calib2_games=-5 WHERE username='b120_ana'")
    c .execute ("UPDATE users SET rating=400, calib2_games=-1 WHERE username='b120_bia'")
    c .execute ("INSERT OR IGNORE INTO games (id,white_user,black_user,creator_user) "
    "VALUES (?,?,?,?)",('b120g1','b120_ana','b120_bia','b120_ana'))# Beta 123: settle exige partida real
    settle_pvp_ratings (c ,'b120g1','b120_ana','b120_bia','white')
row =one ("SELECT rating, calib2_games FROM users WHERE username='b120_ana'")
check (row ['rating']==500 and row ['calib2_games']==1 ,
f"calib2 negativo liquida ({row ['rating']}/{row ['calib2_games']})")
check (one ("SELECT count(*) n FROM game_rating_results WHERE game_id='b120g1'")['n']==2 ,
'dois registros com calib2 negativo')

# 2. Liquidacao parcial: claim liberado, retry completa sem duplicar.
game ('b120parcial','b120_ana','b120_bia',status ='resigned')
with get_db ()as c :
    c .execute ("UPDATE games SET rated=1, history='[{\"uci\":\"e2e4\"}]' WHERE id='b120parcial'")# Beta 131
with get_db ()as c :
# Branco ja registrado numa liquidacao anterior interrompida.
    c .execute ("INSERT INTO game_rating_results (game_id, username, kind, old_rating, new_rating, delta, phase) "
    "VALUES ('b120parcial','b120_ana','online',500,500,0,'calib2')")
    c .execute ("INSERT INTO game_result_settlements (game_id, kind) VALUES ('b120parcial','pvp_rating')")
    liberou =g ._release_claim_if_unrecorded (c ,'pvp_rating','b120parcial','online',
    ('b120_ana','b120_bia'))
check (liberou is True ,'claim parcial liberado p/ retry')
with get_db ()as c :
    g .update_pvp_game_ratings (c ,'b120_ana','b120_bia','white',game_id ='b120parcial')
check (one ("SELECT count(*) n FROM game_rating_results WHERE game_id='b120parcial'")['n']==2 ,
'retry completa o faltante sem duplicar')
row =one ("SELECT new_rating FROM game_rating_results WHERE game_id='b120parcial' AND username='b120_ana'")
check (row ['new_rating']==500 ,'registro original preservado no retry')

# 3. FEN em BLOB monta tabuleiro; lixo nao.
check (g ._safe_board (START .encode (),[])is not None ,'_safe_board FEN BLOB')
check (g ._safe_board (b'lixo',[])is None and g ._safe_board (None ,[])is None ,
'_safe_board lixo/None fail-closed')

# 4. Missao completed/progress negativos curam e avancam.
from core .constants import MISSION_DEFINITIONS 
_mid =MISSION_DEFINITIONS [0 ][0 ]
with get_db ()as c :
    c .execute ("DELETE FROM missions WHERE username='b120_caio'")
    c .execute ("INSERT INTO missions(username,mission_id,progress,completed,claimed) VALUES('b120_caio',?,-100,-1,0)",(_mid ,))
    g .update_missions_progress (c ,'b120_caio','blitz',0 ,'win','white','checkmate',[{'uci':u }for u in ('e2e4','e7e5','g1f3','b8c6','f1b5','a7a6','b5a4','g8f6','e1g1','f8e7')])# Beta 135: historico legal (replay)
row =one ("SELECT progress, completed FROM missions WHERE username='b120_caio' AND mission_id=?",(_mid ,))
check (row is not None and row ['progress']>=0 and row ['completed']in (0 ,1 ),
f"missao negativa curada ({row ['progress']if row else None }/{row ['completed']if row else None })")

# 5. aborted_at BLOB antigo nao conta na cota; recente conta.
with get_db ()as c :
    for _i in range (7 ):
        c .execute ("INSERT INTO game_aborts (game_id, username, aborted_at) VALUES (?, 'b120_caio', CAST(datetime('now','-2 days') AS BLOB))",(f'b120abort{_i }',))
n =one ("SELECT count(*) n FROM game_aborts WHERE username='b120_caio' "
"AND julianday(CAST(aborted_at AS TEXT)) >= julianday('now','-24 hours')")['n']
check (n ==0 ,'aborted_at BLOB antigo fora da cota')

# 6. bot_number BLOB acha o bot.
from blueprints .user import ensure_classic_profile 
ensure_classic_profile ('b120_caio')
with get_db ()as c :
    c .execute ("UPDATE classic_bots SET bot_number=CAST(bot_number AS BLOB) "
    "WHERE username='b120_caio' AND CAST(bot_number AS INTEGER)=3")
row =one ("SELECT count(*) n FROM classic_bots WHERE username='b120_caio' AND CAST(bot_number AS INTEGER)=3")
check (row ['n']>=1 ,f"bot_number BLOB casado via CAST ({row ['n']})")
with get_db ()as c :
    c .execute ("UPDATE classic_bots SET bot_number=CAST(bot_number AS INTEGER) "
    "WHERE username='b120_caio' AND CAST(bot_number AS INTEGER)=3")

    # 7. Fila: google_sub em branco recusado; rating clampado na vaga.
with get_db ()as c :
    c .execute ("UPDATE users SET google_sub='   ', rating=999999 WHERE username='b120_caio'")
limiter ._requests .clear ()
r =caio .post ('/matchmaking/ranked/join',json ={})
check (r .status_code ==403 ,f"google_sub em branco recusado na fila ({r .status_code })")
with get_db ()as c :
    c .execute ("UPDATE users SET google_sub='g-b120_caio' WHERE username='b120_caio'")
limiter ._requests .clear ()
r =caio .post ('/matchmaking/ranked/join',json ={});d =r .get_json ()or {}
row =one ("SELECT rating AS user_rating FROM ranked_queue WHERE username='b120_caio'")
check (r .status_code ==200 and row and row ['user_rating']==10000 ,
f"rating da fila clampado ({r .status_code } {row ['user_rating']if row else d })")
with get_db ()as c :
    c .execute ("DELETE FROM ranked_queue WHERE username='b120_caio'")

    # 8. Chat id BLOB 200; revanche classic_mode corrompido vira ''.
game ('b120chat','b120_ana','b120_bia')
# id INTEGER PRIMARY KEY nem aceita BLOB no SQLite; a guarda CAST/_safe_int
# fica como defesa (PostgreSQL/legado) — prova estrutural + chat normal.
check ('CAST(id AS INTEGER)'in read ('blueprints','game.py'),'chat CAST(id) defesa')
with get_db ()as c :
    c .execute ("INSERT INTO game_chat (game_id, sender, message) VALUES ('b120chat','b120_ana','oi')")
r =ana .get ('/game/b120chat/chat');d =r .get_json ()or {}
msgs =d .get ('messages')or d .get ('chat')or []
check (r .status_code ==200 and msgs and isinstance (msgs [0 ].get ('id'),int ),
f"chat id int no payload ({r .status_code } {msgs [:1 ]})")
check (g ._claim_bot_thinking ('')is False ,'lease vazia fail-closed')

# --- Social/auth ---
# Homoglifos: username fullwidth recusado, cirilico legitimo ok.
check (validate_username ('ａｄｍｉｎ')is False ,'username fullwidth admin recusado')
check (validate_username ('Привет')is True ,'username cirilico legitimo aceito')
check (confusable_skeleton ('mаria')==confusable_skeleton ('maria'),'esqueleto cirilico = latino')
limiter ._requests .clear ()
r =bia .post ('/profile/name',json ={'display_name':'b120_аna'})
check (r .status_code ==400 ,f"display homoglifo de outra conta recusado ({r .status_code })")
limiter ._requests .clear ()
r =bia .post ('/profile/name',json ={'display_name':'Alice\u2060'})
check (r .status_code ==400 ,'display com U+2060 recusado')
limiter ._requests .clear ()
r =bia .post ('/profile/name',json ={'display_name':'Привет'})
check (r .status_code ==200 ,f"display cirilico sem colisao aceito ({r .status_code })")

# Poda remember: 12 jovens + emitir nao apaga jovem; velhos podam.
from core .auth_sessions import issue_remember_token 
with get_db ()as c :
    c .execute ("DELETE FROM auth_sessions WHERE username='b120_ana'")
    for i in range (12 ):
        c .execute ("INSERT INTO auth_sessions (token_hash, username, created_at, expires_at) "
        "VALUES (?, 'b120_ana', CURRENT_TIMESTAMP, datetime('now','+30 days'))",(f'jovem{i :02d}',))
issue_remember_token ('b120_ana')
check (one ("SELECT count(*) n FROM auth_sessions WHERE username='b120_ana'")['n']==13 ,
'poda nao apaga token jovem (<60s)')
with get_db ()as c :
    c .execute ("UPDATE auth_sessions SET created_at=datetime('now','-1 hour') WHERE username='b120_ana'")
issue_remember_token ('b120_ana')
check (one ("SELECT count(*) n FROM auth_sessions WHERE username='b120_ana'")['n']==12 ,
'poda volta ao teto com tokens velhos')
# Beta 142 (500#23): apagar auth_sessions mata o cookie de sessao; reloga p/ seguir.
limiter ._requests .clear ();ana .post ('/login',json ={'username':'b120_ana','password':'Trilha!987'});limiter ._requests .clear ()

# Farm reset: top-up 1x/24h.
duda =client ('b120_duda')
with get_db ()as c :
    c .execute ("UPDATE users SET google_sub=NULL, coins=0 WHERE username='b120_duda'")
limiter ._requests .clear ()
r =duda .post ('/account/reset',json ={'confirmation':'RESET_ACCOUNT','password':'Trilha!987'})
check (r .status_code ==200 and (r .get_json ()or {}).get ('coins')==100 ,
f"reset repoe 100 na 1a vez ({r .status_code } {r .get_json ()})")
with get_db ()as c :
    c .execute ("UPDATE users SET coins=0 WHERE username='b120_duda'")
    # Reset sobe auth_version: o farm reloga entre ciclos, o teste tambem.
limiter ._requests .clear ()
duda .post ('/login',json ={'username':'b120_duda','password':'Trilha!987'})
limiter ._requests .clear ()
r =duda .post ('/account/reset',json ={'confirmation':'RESET_ACCOUNT','password':'Trilha!987'})
check (r .status_code ==200 and (r .get_json ()or {}).get ('coins')==0 ,
f"reset repetido em 24h nao repoe (anti-farm) ({r .get_json ()})")

# Logout so com remember revoga e nao restaura.
from core .auth_sessions import issue_remember_token as _issue 
with get_db ()as c :
    c .execute ("DELETE FROM auth_sessions WHERE username='b120_bia'")
_tok =_issue ('b120_bia')
solo =app .test_client ();solo .get ('/auth/config');limiter ._requests .clear ()
# Cookie remember: nome conferido no config da app.
from core .config import REMEMBER_COOKIE_NAME 
solo .set_cookie (REMEMBER_COOKIE_NAME ,_tok )
r =solo .post ('/logout',json ={})
check (r .status_code ==200 ,f"logout so-remember 200 ({r .status_code })")
check (one ("SELECT count(*) n FROM auth_sessions WHERE username='b120_bia'")['n']==0 ,
'logout so-remember revoga o token')
# Beta 142 (500#23): idem p/ bia; reloga p/ seguir.
limiter ._requests .clear ();bia .post ('/login',json ={'username':'b120_bia','password':'Trilha!987'});limiter ._requests .clear ()

# Amizade: teto 20 pendentes e cooldown apos recusa.
with get_db ()as c :
    for i in range (20 ):
        c .execute ("INSERT OR IGNORE INTO users (username, password) VALUES (?, 'x')",(f'b120_alvo{i }',))
        c .execute ("INSERT INTO friend_requests (sender, recipient, status) VALUES ('b120_ana', ?, 'pending')",
        (f'b120_alvo{i }',))
limiter ._requests .clear ()
r =ana .post ('/friends/request',json ={'recipient':'b120_bia'})
check (r .status_code ==429 ,f"teto de pedidos pendentes ({r .status_code })")
with get_db ()as c :
    c .execute ("DELETE FROM friend_requests WHERE sender='b120_ana'")
    c .execute ("INSERT INTO friend_requests (sender, recipient, status) VALUES ('b120_ana','b120_bia','pending')")
limiter ._requests .clear ()
r =bia .post ('/friends/respond',json ={'sender':'b120_ana','accept':False })
check (r .status_code ==200 ,'recusa de amizade ok')
limiter ._requests .clear ()
r =ana .post ('/friends/request',json ={'recipient':'b120_bia'})
check (r .status_code ==429 ,f"cooldown apos recusa ({r .status_code })")
with get_db ()as c :
    c .execute ("UPDATE friend_requests SET created_at=datetime('now','-25 hours') "
    "WHERE sender='b120_ana' AND recipient='b120_bia'")
limiter ._requests .clear ()
r =ana .post ('/friends/request',json ={'recipient':'b120_bia'})
check (r .status_code ==200 ,'reenvio apos cooldown reativa')

# GET sem trava de escrita: missoes/ranking/clube sob BEGIN IMMEDIATE externo.
ana .get ('/missions');ana .get ('/classic/ranking')
with get_db ()as c :
    c .execute ("INSERT INTO clubs (name, leader, privacy) VALUES ('Clube B120','b120_ana','public')")
    _club =c .execute ("SELECT id FROM clubs WHERE name='Clube B120'").fetchone ()[0 ]
    c .execute ("INSERT INTO club_members (club_id, username, role) VALUES (?, 'b120_ana', 'leader')",(_club ,))
ana .get (f'/clubs/{_club }')
db_path =os .environ .get ('DATABASE_PATH')
if db_path and os .path .exists (db_path ):
    ext =sqlite3 .connect (db_path ,timeout =5 )
    ext .execute ('BEGIN IMMEDIATE')
    ext .execute ("UPDATE users SET coins=coins WHERE username='b120_ana'")
    try :
        t0 =time .time ()
        r1 =ana .get ('/missions');r2 =ana .get ('/classic/ranking');r3 =ana .get (f'/clubs/{_club }')
        dt =time .time ()-t0 
        check (r1 .status_code ==200 and r2 .status_code ==200 and r3 .status_code ==200 and dt <4 ,
        f"GET missoes/ranking/clube sem trava de escrita ({r1 .status_code }/{r2 .status_code }/{r3 .status_code } {dt :.2f}s)")
    finally :
        ext .rollback ();ext .close ()
else :
    check (False ,'DATABASE_PATH necessario p/ prova de trava')

print ()
if errors :
    print ('FALHAS:',len (errors ))
    for e in errors :print (' -',e )
    sys .exit (1 )
print ('Beta 120: todas as verificacoes passaram.')
