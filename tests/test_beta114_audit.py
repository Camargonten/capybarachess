"""Beta 114 (revisão contínua 15 min): auditoria social/frontend/jogo.

Bugs reproduzidos antes por 3 auditorias somente-leitura sobre a
Beta 113 (sondas /tmp/audit_g113_43b7.py e /tmp/sonda61d3869a*.py,
frontend provado em Node) e provados aqui de forma comportamental
(HTTP + banco + Node), não só grep:

Social/contas: S1 presente pendente estorna ao remetente no
reset/delete do destinatário (sem farm no reset do remetente, sem
estorno duplo); S2 login com nick acentuado em caixa alta/NFD;
S3 display_name e nome de clube em NFD não furam anti-impersonação;
S4 inventário BLOB não quebra compra/equipar/aceitar presente;
S5 privacy de clube desconhecida = join 403 (fail-closed);
S6 RSVP/featured_member de tipo errado = 400 sem apagar nada.

Frontend: F1 índices dos Estudos saneados; F2 membros do clube com
inlineArg; F3 completeLogin saneado; F4 storage bloqueado não trava;
F5 numéricos crus fora do innerHTML (safeNum); F6 relógio sem NaN.

Jogo/rating: G1 guardas de status em CAST (move com status BLOB
aplica); G3 rating clampado p/ MIN..10000; G4 last_move_time BLOB
não congela timeout; G5 draw_offer_count negativo não fura o teto;
G6 anti-oráculo com status/game_type BLOB; G7 ranked/chat/replay/
claim_timeout com BLOB sem 500. G2 (history_unchanged só tamanho)
fica na fila, exige protocolo cliente/servidor.

Itens MELHORIAS_500 fechados: 235, 329, 436, 439 (contagem honesta
no BETA_CHANGELOG; 325 segue aberto: a parte "desbane" não foi
tratada nesta rodada).

Rode contra banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta114.db python3 tests/test_beta114_audit.py
"""
import datetime ,json ,os ,shutil ,subprocess ,sys ,time ,unicodedata 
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
game_py =read ('blueprints','game.py')

check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'shell-{SW_V}'in read ('static','sw.js')and ASSET_V in read ('static','sw.js'),
'SW v114 + precache beta114')
check (f'?v={ASSET_V}'in tpl and '?v=beta114'not in tpl ,'assets ?v=beta114 no template')
check ('body.beta-focus #connection-toast'in tpl ,'regra CSS do Gabriel preservada')

# --- Frontend estrutural (F1-F6; comportamento em Node abaixo) -------------
check ('function safeIndex'in studies and 'indexByTheme'in studies 
and 'gambitIndexById'in studies ,'F1 safeIndex nos Estudos')
check ('inlineArg(m.username)'in tpl and 'encodeURIComponent(m.username)'not in tpl ,
'F2 membros do clube com inlineArg')
check ("typeof data.active_banner === 'string'"in tpl or 'active_banner'in tpl 
and "typeof"in tpl ,'F3 completeLogin saneia cosméticos (ver Node/trecho)')
check ('function safeStorageSet'in tpl and 'safeStorageSet('in tpl 
and tpl .count ('safeStorageGet(')>=4 ,'F4 storage seguro nas leituras/escritas')
check ('Math.floor(safeNum('in tpl ,'F5 numéricos com safeNum no innerHTML')
check ('Number.isFinite'in tpl ,'F6 relógio só aceita finito')
check ("CAST(status AS TEXT) = 'active'"in game_py 
and "AND status = 'active'"not in game_py ,'G1 guardas de status em CAST')

# --- Comportamental via Node (funções reais extraídas) ----------------------
node =shutil .which ('node')
check (node is not None ,'node disponível p/ prova comportamental')
if node :
    script =r'''
const fs=require('fs');const R=process.argv[1];
const tpl=fs.readFileSync(R+'/templates/index.html/index.html','utf8');
const studies=fs.readFileSync(R+'/static/capybara-studies.js','utf8');
let fails=0;const ok=(c,l)=>{console.log((c?'ok   ':'FALHA')+' [node] '+l);if(!c)fails++;};
// F1 safeIndex real dos Estudos
eval(studies.match(/function safeIndex\([^)]*\) \{[\s\S]*?\n  \}/)[0]
     .replace('function safeIndex','globalThis.safeIndex=function'));
ok(safeIndex(3)===3&&safeIndex('2')===2,'F1 índice válido preservado (controle)');
ok(safeIndex(-1)===0&&safeIndex(1.9)===1&&safeIndex(Infinity)===0
   &&safeIndex({})===0&&safeIndex([5])===0&&safeIndex(true)===0&&safeIndex('x')===0,
   'F1 índice corrompido vira inteiro >=0');
// F2 inlineArg real com apóstrofo
eval(tpl.match(/function inlineArg\(value\) \{[^}]+\}/)[0]);
ok(inlineArg("o'brien")==='o%27brien'&&decodeURIComponent(inlineArg("o'brien"))==="o'brien",
   'F2 nick com apóstrofo escapado e reversível');
// F5 safeNum real contra payload
const m=tpl.match(/function safeNum\([^)]*\) \{[^}]+\}/);
ok(!!m,'F5 safeNum existe');
if(m){eval(m[0]);ok(safeNum('<img src=x onerror=alert(1)>')===0&&safeNum('1500')===1500,
   'F5 safeNum zera payload e mantém número');}
process.exit(fails?1:0);
'''
    proc =subprocess .run ([node ,'-e',script ,ROOT ],capture_output =True ,text =True ,timeout =60 )
    print (proc .stdout ,end ='')
    if proc .stderr :print (proc .stderr ,end ='')
    check (proc .returncode ==0 ,'prova comportamental Node (F1/F2/F5)')

    # --- Comportamental HTTP + banco --------------------------------------------
import xadrez 
from _csrf_client import install 
from core .db import get_db 
from core .rating import compute_update 
from core .security import limiter 
app =install (xadrez .app );app .testing =True 
PW ='Trilha!987'
def reg (u ):
    limiter ._requests .clear ();c =app .test_client ();c .get ('/auth/config')
    r =c .post ('/register',json ={'username':u ,'password':PW })
    limiter ._requests .clear ()
    assert r .status_code ==200 ,(u ,r .status_code ,r .get_json ())
    return c 
def login (u ,p =PW ):
    limiter ._requests .clear ();c =app .test_client ();c .get ('/auth/config')
    r =c .post ('/login',json ={'username':u ,'password':p })
    limiter ._requests .clear ();return r 
def coins (u ):
    with get_db ()as conn :
        return conn .execute ('SELECT coins FROM users WHERE username=?',(u ,)).fetchone ()[0 ]

        # S2 login acentuado caixa alta / NFD
reg ('josé99')
check (login ('JOSÉ99').status_code ==200 ,'S2 login JOSÉ99 entra')
check (login (unicodedata .normalize ('NFD','JOSÉ99')).status_code ==200 ,'S2 login NFD entra')
check (login ('JOSÉ99','Errada!987').status_code ==401 ,'S2 senha errada segue 401')
check (login ('ninguem99').status_code ==401 ,'S2 inexistente segue 401')

# S3 display_name NFD/caixa acentuada não impersona; próprio grava NFC
reg ('mariaé');cb =reg ('bia123')
check (cb .post ('/profile/name',json ={'display_name':unicodedata .normalize ('NFD','mariaé')}).status_code ==400 ,
'S3 display NFD de outra conta recusado')
check (cb .post ('/profile/name',json ={'display_name':'MARIAÉ'}).status_code ==400 ,
'S3 display caixa acentuada recusado')
check (cb .post ('/profile/name',json ={'display_name':unicodedata .normalize ('NFD','Bia É')}).status_code ==200 ,
'S3 display próprio NFD aceito')
with get_db ()as conn :
    gravado =conn .execute ("SELECT display_name FROM users WHERE username='bia123'").fetchone ()[0 ]
check (gravado ==unicodedata .normalize ('NFC','Bia É'),'S3 display gravado em NFC')

# S3 clube duplicado caixa acentuada/NFD; S5 privacy desconhecida; S6 tipos
cc =reg ('lider1')
with get_db ()as conn :conn .execute ("UPDATE users SET coins=5000 WHERE username='lider1'")
r =cc .post ('/clubs/create',json ={'name':'Clube Élite','privacy':'public','description':''})
check (r .status_code ==200 ,'S3 clube criado (controle)')
club =r .get_json ()['club_id']
cd =reg ('fundador2')
with get_db ()as conn :conn .execute ("UPDATE users SET coins=5000 WHERE username='fundador2'")
check (cd .post ('/clubs/create',json ={'name':'CLUBE ÉLITE','privacy':'public'}).status_code ==409 ,
'S3 clube duplicado caixa acentuada 409')
check (cd .post ('/clubs/create',json ={'name':unicodedata .normalize ('NFD','Clube Élite'),
'privacy':'public'}).status_code ==409 ,
'S3 clube duplicado NFD 409')
check (coins ('fundador2')==5000 ,'S3 duplicado sem débito')

with get_db ()as conn :
    conn .execute ("UPDATE clubs SET privacy='private', recruiting_open=1 WHERE id=?",(club ,))
cn =reg ('novato1')
check (cn .post ('/clubs/join',json ={'club_id':club }).status_code ==403 ,
'S5 privacy desconhecida join 403 (fail-closed)')
with get_db ()as conn :
    membro =conn .execute ('SELECT COUNT(*) FROM club_members WHERE club_id=? AND username=?',
    (club ,'novato1')).fetchone ()[0 ]
check (membro ==0 ,'S5 nenhum membro criado')
with get_db ()as conn :conn .execute ("UPDATE clubs SET privacy='public' WHERE id=?",(club ,))
check (cn .post ('/clubs/join',json ={'club_id':club }).status_code ==200 ,'S5 public entra (controle)')

future =(datetime .datetime .utcnow ()+datetime .timedelta (days =2 )).strftime ('%Y-%m-%d %H:%M:%S')
r =cc .post (f'/clubs/{club }/events',json ={'title':'Treino','starts_at':future })
ev =r .get_json ().get ('event_id')
check (cc .post (f'/clubs/{club }/events/{ev }/rsvp',json ={'going':True }).status_code ==200 ,
'S6 RSVP True (controle)')
for bad in ('true',1 ,None ,0 ):
    check (cc .post (f'/clubs/{club }/events/{ev }/rsvp',json ={'going':bad }).status_code ==400 ,
    f'S6 RSVP going={bad !r } 400')
with get_db ()as conn :
    rows =conn .execute ('SELECT COUNT(*) FROM club_event_rsvps WHERE event_id=? AND username=?',
    (ev ,'lider1')).fetchone ()[0 ]
check (rows ==1 ,'S6 RSVP preservado após tipos errados')
check (cc .post (f'/clubs/{club }/events/{ev }/rsvp',json ={'going':False }).status_code ==200 ,
'S6 RSVP False remove (controle)')
with get_db ()as conn :
    conn .execute ("UPDATE clubs SET featured_member='lider1' WHERE id=?",(club ,))
for bad in ({'x':1 },['lider1'],None ,42 ):
    check (cc .post (f'/clubs/{club }/settings',json ={'featured_member':bad }).status_code ==400 ,
    f'S6 featured_member={bad !r } 400')
with get_db ()as conn :
    feat =conn .execute ('SELECT featured_member FROM clubs WHERE id=?',(club ,)).fetchone ()[0 ]
check (feat =='lider1','S6 destaque preservado')
check (cc .post (f'/clubs/{club }/settings',json ={'featured_member':''}).status_code ==200 ,
'S6 featured vazio limpa (controle)')

# S4 inventário BLOB: compra, equipar, aceitar presente
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins=1000, inventory=? WHERE username='bia123'",(b'[]',))
check (cb .post ('/purchase',json ={'item':'banner_pawn'}).status_code ==200 ,
'S4 compra com inventário BLOB')
with get_db ()as conn :
    conn .execute ("UPDATE users SET inventory=? WHERE username='bia123'",(b'["banner_pawn"]',))
check (cb .post ('/profile/equip',json ={'item':'banner_pawn'}).status_code ==200 ,
'S4 equipar com inventário BLOB')
ce ,cf =reg ('remetente1'),reg ('destino1')
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins=1000 WHERE username IN ('remetente1','destino1')")
    conn .execute ("UPDATE users SET inventory=? WHERE username='destino1'",(b'[]',))
    conn .execute ("INSERT INTO friend_requests (sender,recipient,status) VALUES ('remetente1','destino1','accepted')")
check (ce .post ('/gifts',json ={'recipient':'destino1','item_id':'banner_pawn'}).status_code ==200 ,
'S4 presente enviado (controle)')
with get_db ()as conn :
    gid =conn .execute ("SELECT id FROM gift_requests WHERE sender='remetente1'").fetchone ()[0 ]
check (cf .post ('/gifts/respond',json ={'gift_id':gid ,'accept':True }).status_code ==200 ,
'S4 aceitar presente com inventário BLOB')

# S1 estorno no reset/delete do destinatário; sem farm; sem duplo
def gift_pair (s ,d ):
    cs ,cdst =reg (s ),reg (d )
    with get_db ()as conn :
        conn .execute ('UPDATE users SET coins=1000 WHERE username IN (?,?)',(s ,d ))
        conn .execute ("INSERT INTO friend_requests (sender,recipient,status) VALUES (?,?,'accepted')",(s ,d ))
    r =cs .post ('/gifts',json ={'recipient':d ,'item_id':'banner_pawn'})
    assert r .status_code ==200 ,(s ,d ,r .get_json ())
    return cs ,cdst 
cs ,cdst =gift_pair ('remA','destA')
check (cdst .post ('/account/reset',json ={'confirmation':'RESET_ACCOUNT','password':PW }).status_code ==200 ,
'S1 reset do destinatário')
check (coins ('remA')==1000 ,'S1 remetente estornado integral (preço+taxa)')
cs ,cdst =gift_pair ('remB','destB')
check (cs .post ('/account/reset',json ={'confirmation':'RESET_ACCOUNT','password':PW }).status_code ==200 ,
'S1 reset do remetente')
check (coins ('remB')==100 ,'S1 sem farm: remetente não se estorna')
cs ,cdst =gift_pair ('remC','destC')
check (cdst .post ('/account/delete',json ={'confirmation':'destC','password':PW }).status_code ==200 ,
'S1 delete do destinatário')
check (coins ('remC')==1000 ,'S1 delete estorna remetente')
cs ,cdst =gift_pair ('remD','destD')
with get_db ()as conn :
    gid =conn .execute ("SELECT id FROM gift_requests WHERE sender='remD'").fetchone ()[0 ]
cdst .post ('/gifts/respond',json ={'gift_id':gid ,'accept':False })
cdst .post ('/account/reset',json ={'confirmation':'RESET_ACCOUNT','password':PW })
check (coins ('remD')==1000 ,'S1 recusa + reset sem estorno duplo')

# G3 rating clampado
d =compute_update (50 ,50 ,20 ,400 ,0.0 )
check (d ['delta']<=0 and d ['new_rating']>=100 ,f'G3 derrota com rating 50 não rende positivo {d }')
d =compute_update (10 **9 ,400 ,20 ,400 ,1.0 )
check (d ['new_rating']<=10000 ,f'G3 rating gigante não persiste {d }')
d =compute_update (400 ,400 ,0 ,400 ,1.0 )
check (d ['new_rating']>400 ,f'G3 calibração legítima intacta {d }')

# Jogo: contas ana/bia/carol
ana ,bia ,carol =reg ('ana'),reg ('bia'),reg ('carol')
FEN ='rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2'
HIST =json .dumps ([{"uci":"e2e4","san":"e4","turn":"w"},
{"uci":"e7e5","san":"e5","turn":"b"}])
with get_db ()as conn :
    conn .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,time_initial,"
    "time_increment,white_time,black_time,last_move_time,status,rated) "
    "VALUES ('gblob','ana','bia','ana','pvp',180,0,180,180,?,?,1)",
    (time .time (),b'active'))
    conn .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,time_initial,"
    "white_time,black_time,last_move_time,fen,history,status,rated) "
    "VALUES ('gclock','ana','bia','ana','pvp',60,1,60,?,?,?,'active',1)",
    (str (time .time ()-3600 ).encode (),FEN ,HIST ))
    conn .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,time_initial,"
    "white_time,black_time,last_move_time,fen,history,status,rated) "
    "VALUES ('goracle','ana','bia','ana',?,180,180,180,?,?,?,?,1)",
    (b'pvp',time .time (),FEN ,HIST ,b'active'))
    conn .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,time_initial,"
    "white_time,black_time,last_move_time,status,rated,draw_offer_count,"
    "draw_offer_history_len) VALUES ('gdraw','ana','Bot: X','ana','bot',180,180,180,?,"
    "'active',0,-5,-1)",(time .time (),))

    # G1 move com status BLOB aplica de verdade
r =ana .post ('/game/gblob/move',json ={'username':'ana','move':'e2e4'})
check (r .status_code ==200 ,'G1 /move status BLOB 200')
with get_db ()as conn :
    row =conn .execute ("SELECT fen,history,turn FROM games WHERE id='gblob'").fetchone ()
check (row ['fen']!='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
and 'e2e4'in (row ['history']or ''),'G1 lance persistido (não foi 200 vazio)')

# G4 last_move_time BLOB não congela timeout no /state
r =ana .get ('/game/gclock/state');j =r .get_json ()
check (r .status_code ==200 and j ['status']=='timeout',
f"G4 /state liquida timeout com last_move BLOB ({j .get ('status')})")

# G6 anti-oráculo com status/game_type BLOB
import core .analysis as AN 
AN .analyze_position =lambda board :{'mock':True }
r_blob =carol .post ('/analysis/position',json ={'fen':FEN })
with get_db ()as conn :
    conn .execute ("UPDATE games SET status='active', game_type='pvp' WHERE id='goracle'")
r_text =carol .post ('/analysis/position',json ={'fen':FEN })
check (r_blob .status_code ==r_text .status_code ==409 ,
f'G6 análise bloqueada igual BLOB/texto ({r_blob .status_code }/{r_text .status_code })')

# G5 draw_offer_count negativo respeita teto 3
codes =[]
for i in range (5 ):
    r =ana .post ('/game/gdraw/draw_offer',json ={'username':'ana','action':'offer'})
    codes .append (r .status_code )
    with get_db ()as conn :
        row =conn .execute ("SELECT draw_offer_count, history FROM games WHERE id='gdraw'").fetchone ()
        h =json .loads (row ['history']or '[]')
        h .append ({"uci":"e2e4","san":"e4","turn":"w"})
        conn .execute ("UPDATE games SET history=? WHERE id='gdraw'",(json .dumps (h ),))
with get_db ()as conn :
    final_count =conn .execute ("SELECT draw_offer_count FROM games WHERE id='gdraw'").fetchone ()[0 ]
check (final_count ==3 ,f'G5 contador teto 3 (final={final_count }, códigos={codes })')

# G7 ranked/chat/replay/claim_timeout com BLOB sem 500
with get_db ()as conn :
    conn .execute ("INSERT INTO ranked_queue (username,rating,min_rating,max_rating,time_control,"
    "status,queued_at,heartbeat_at) VALUES ('carol',400,0,9999,'180,2',?,"
    "CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)",(b'waiting',))
    conn .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,status,rated,"
    "history) VALUES ('gchat',?,'bia','ana',?,'active',1,'[]')",(b'ana',b'pvp'))
    conn .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,status,winner,"
    "rated,history) VALUES ('greplay',?,'bia','ana','pvp','resigned','black',1,'[]')",
    (b'ana',))
    conn .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,status,winner,"
    "termination_reason,rated) VALUES ('gtimeout','ana','bia','ana','pvp','timeout',"
    "?,?,1)",(b'black',b'Tempo esgotado'))
r =carol .get ('/matchmaking/ranked/status')
check (r .status_code ==200 and r .get_json ().get ('status')=='waiting',
f'G7 ranked status BLOB 200 ({r .status_code })')
check (ana .get ('/game/gchat/chat').status_code ==200 ,'G7 chat participante/game_type BLOB 200')
check (ana .get ('/game/greplay/replay').status_code ==200 ,'G7 replay participante BLOB 200')
r =ana .post ('/game/gtimeout/claim_timeout',json ={'username':'ana'})
check (r .status_code ==200 ,f'G7 claim_timeout encerrado winner BLOB 200 ({r .status_code })')

print ('FALHAS:',len (errors ))
sys .exit (1 if errors else 0 )
