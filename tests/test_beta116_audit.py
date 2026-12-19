"""Beta 116 (revisão contínua 15 min): 3 auditorias somente-leitura.

Jogo: rollback parcial do rematch sem desfazer presença (#10),
liquidação com game_id explícito fail-closed (#45), idempotência
BLOB (moedas/rating/claim), histórico por paridade, incremento
negativo clampado, selo fail-closed, bot_name BLOB, cleanup CAST,
esgotamento com aviso sem consumir claim (#42), lease com expurgo
(#48) e menores (claim_draw/draw_offer/active). Social/user/auth:
remember fail-closed, presente BLOB/desconhecido, IntegrityError
409 (#78), GET clube com payload fresco (#83 parcial: sync antes
da leitura, pagamento preservado), XP/checkin/meta BLOB, mute BLOB,
enquete/RSVP fail-closed, teto/cooldown de guerra, reset/delete
CAST, Estudos/promo BLOB, notificações/perfil CAST, Google CAST
(#86) e JPEG corta no primeiro EOI real. Frontend: missões 101/101,
ajuda 40/40, loja 38/38 + raridades 5/5 e earned_note 5/5 nos 6
idiomas (Node), walker escopado/data-no-translate/setLocalizedText.

Rode contra banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta116.db python3 tests/test_beta116_audit.py
"""
import datetime ,hashlib ,json ,logging ,os ,shutil ,sqlite3 ,subprocess ,sys ,time 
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
tpl =__import__ ('i18n_fonte').com_dicionarios (tpl )# Beta 293 (item 6): dicionarios em static/i18n/
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'shell-{SW_V}'in read ('static','sw.js')and f'?v={ASSET_V}'in tpl ,'SW/assets beta116')
check ('body.beta-focus #connection-toast'in tpl ,'regra CSS do Gabriel preservada')
check ('localizeMissionTitle(mission.title)'in tpl and 'localizeEarnedNote(mission.earned_note)'in tpl ,
'F1 loadMissions localiza titulo/earned_note')
check ('function localizeEarnedNote'in tpl and 'function setLocalizedText'in tpl 
and 'function renderHelpSection'in tpl ,'F3/F4/F5 helpers frontend')
check (tpl .count ('data-no-translate')>=8 ,'F7 data-no-translate nas listas do usuario')
check ('delete button.childNodes[i].__capybaraText'in read ('static','capybara-beta.js'),
'F6 refreshNavLabels limpa cache de traducao')

node =shutil .which ('node')
check (node is not None ,'node disponivel')
if node :
    script =r"""
const fs=require('fs');
const html=fs.readFileSync('templates/index.html/index.html','utf8');
const lines=html.split('\n');
const find=(re,from=0)=>{for(let i=from;i<lines.length;i++)if(re.test(lines[i]))return i+1;throw new Error(String(re))};
const seg=(a,b)=>lines.slice(a-1,b).join('\n');
let scripts=[...html.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]);
scripts.forEach(code=>{new Function(code)});
let fails=0;const ok=(c,l)=>{console.log((c?'ok   ':'FALHA')+' [node] '+l);if(!c)fails++};
ok(scripts.length>=1,'inline sintaxe ok');
const dictCode = `
const pagePhrases = {}; const additionalPagePhrases = {}; const featurePhrases = {};
for (const lang of ['pt','en','es','fr','ru','de','hi','zh','uk','tr','ar']) {
  const sandbox = { window: {} };
  require('vm').runInNewContext(fs.readFileSync('static/i18n/' + lang + '.js', 'utf8'), sandbox);
  const dict = sandbox.window.__capybaraI18n[lang];
  const idx = { en: 0, es: 1, fr: 2 }[lang];
  if (idx !== undefined) for (const [src, tr] of Object.entries(dict.page || {})) {
    if (!pagePhrases[src]) pagePhrases[src] = [];
    pagePhrases[src][idx] = tr;
  }
  if (dict.additional && Object.keys(dict.additional).length) additionalPagePhrases[lang] = dict.additional;
  if (dict.feature && Object.keys(dict.feature).length) featurePhrases[lang] = dict.feature;
}`;
const missionFn=find(/function localizeMissionTitle/);
const earnedFn=find(/function localizeEarnedNote/);
const sealFn=find(/function localizeSealDescription/);
const staticFn=find(/function localizeStaticPhrase/);
const featureFn=find(/function translateFeaturePhrase/);
const helpLine=find(/const HELP_ITEMS/);
const shopLine=find(/const shopCatalog/);
const shopEnd=find(/^\s*\];/,shopLine); /* Ciclo 4: ate o ];, nao +19 linhas fixas */
let code="let currentLanguage='en';\n"+dictCode+"\n"+seg(missionFn,earnedFn-4)
 +"\n"+seg(earnedFn,sealFn-2)+"\n"+seg(staticFn,featureFn+7)+"\n"+seg(helpLine,helpLine)
 +"\n"+seg(shopLine,shopEnd)
 +";globalThis.__x={featurePhrases,additionalPagePhrases,pagePhrases,localizeMissionTitle,localizeEarnedNote,HELP_ITEMS,shopCatalog,setLang:l=>currentLanguage=l};";
eval(code);
const x=globalThis.__x, langs=['en','es','fr','ru','de','hi'];
const present=(l,p)=>!!(x.featurePhrases[l]?.[p]||x.additionalPagePhrases[l]?.[p]||x.pagePhrases[p]);
const py=fs.readFileSync('core/constants.py','utf8');
const missions=[...py.matchAll(/^\s+MissionDefinition\((\d+), '([^']+)',/gm)].map(m=>[+m[1],m[2]]);
ok(missions.length===101,'101 missoes no catalogo ('+missions.length+')');
for(const l of langs){x.setLang(l);
 const miss=missions.filter(([id,t])=>x.localizeMissionTitle(t)===t);
 ok(miss.length===0,l+' missoes 101/101'+(miss.length?' faltam '+miss.map(m=>m[0]):''));
 const help=x.HELP_ITEMS.flat();
 ok(help.length===40&&help.every(p=>present(l,p)),l+' ajuda 40/40');
 const shop=x.shopCatalog.map(i=>i[1]);
 ok(shop.length===95&&shop.every(p=>present(l,p)),l+' loja 95/95 (Ciclo 9: +3 conjunto Sakura; Ciclo 8: +3 conjunto Festa Junina; Ciclo 5: +3 capas)');
 ok(['Comum','Rara','Épica','Lendária','Mítica'].every(p=>present(l,p)),l+' raridades 5/5');
 const notes=['Conquistada contra o tempo · 2026-12-01','Conquistada pelo rating recorde · 2026-12-01',
  'Conquistada nos Gambitos · 2026-12-01','Conquistada nos Estudos · 2026-12-01',
  'Conquistada contra Vitória · vitória · 2026-12-01'];
 ok(notes.every(n=>x.localizeEarnedNote(n)!==n)&&x.localizeEarnedNote(notes[4]).includes('Vitória'),
    l+' earned_note 5/5 sem traduzir nick');
}
x.setLang('pt');
ok(x.localizeMissionTitle(missions[0][1])===missions[0][1],'pt passthrough missao (controle)');
process.exit(fails?1:0);
"""
    proc =subprocess .run ([node ,'-e',script ],cwd =ROOT ,capture_output =True ,text =True ,timeout =120 )
    print (proc .stdout ,end ='')
    if proc .stderr :print (proc .stderr ,end ='')
    check (proc .returncode ==0 ,'prova Node (traducoes F2/F3/F4/F9)')

import xadrez 
from _csrf_client import install 
from core .db import get_db ,cleanup_ephemeral_sessions 
import core .db as db_mod 
from core .security import limiter ,google_account_is_linked 
from core .auth_sessions import (issue_remember_token ,authenticate_remember_token ,
revoke_user_sessions ,revoke_rotated_predecessors )
from blueprints .social import _club_is_muted ,_club_week_key 
from blueprints .user import _strip_jpeg_exif ,_study_puzzle_themes 
import blueprints .game as g 
from core import rating as rating_mod 
from core .rating import settle_pvp_ratings ,_settle_bermuda_bot_rating 
app =install (xadrez .app );app .testing =True 
START ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
def user (u ,coins =100 ,rating =400 ):
    with get_db ()as c :
        c .execute ("INSERT OR REPLACE INTO users (username,password,coins,rating,calibrated,google_sub) VALUES (?,?,?,?,1,?)",
        (u ,'x',coins ,rating ,'g-'+u ))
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
def game (gid ,w ,b ,status ='active',gtype ='pvp',hist =None ,fen =START ,turn ='w',
ti =180 ,tinc =2 ,wt =180 ,bt =180 ,winner =None ,extra =''):
    with get_db ()as c :
        c .execute (f"INSERT INTO games (id,white_user,black_user,creator_user,game_type,status,winner,fen,history,turn,time_initial,time_increment,white_time,black_time,last_move_time,rated {extra }) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0 {',1'if extra else ''})",
        (gid ,w ,b ,w if isinstance (w ,str )else 'x',gtype ,status ,winner ,fen ,
        json .dumps (hist or []),turn ,ti ,tinc ,wt ,bt ,time .time ()))
def q (sql ,p =()):
    with get_db ()as c :return c .execute (sql ,p ).fetchall ()
def one (sql ,p =()):
    r =q (sql ,p );return r [0 ]if r else None 

    # --- Jogo (G1-G11) ---
for u in ['ana','bia','caio','duda','eva','fred','gabi','uma']:
    user (u )
game ('g-rest','ana','Bot: X',gtype ='bot',status ='checkmate',winner ='white',extra =',restored')
with get_db ()as c :paid =g .award_game_coins (c ,'g-rest','ana',50 )
check (paid ==0 and one ("SELECT coins FROM users WHERE username='ana'")[0 ]==100 ,'G2 award restored fora de rota nao paga')
with get_db ()as c :
    c .execute ("INSERT INTO game_coin_awards (game_id,username,amount) VALUES (?,?,5)",(sqlite3 .Binary (b'g-blob'),'bia'))
    paid =g .award_game_coins (c ,'g-blob','bia',50 )
check (paid ==0 and one ("SELECT coins FROM users WHERE username='bia'")[0 ]==100 ,'G3 coin award BLOB previo nao duplica')
with get_db ()as c :
    try :claim =g .claim_result_settlement (c ,'pvp_rating')
    except TypeError :claim ='typeerror'
check (claim is False ,'G2 claim sem game_id/rota fail-closed False')
with get_db ()as c :
    c .execute ("INSERT INTO game_result_settlements (game_id,kind) VALUES (?,?)",(sqlite3 .Binary (b'g-claim'),sqlite3 .Binary (b'pvp_rating')))
    try :claim2 =g .claim_result_settlement (c ,'pvp_rating','g-claim')
    except TypeError :claim2 ='typeerror'
check (claim2 is False ,'G3 claim settlement BLOB previo reconhecido')
with get_db ()as c :
    c .execute ("INSERT INTO game_rating_results (game_id,username,kind,mode,old_rating,new_rating,delta,phase) VALUES (?,?,?,'',400,500,100,'fide')",(sqlite3 .Binary (b'g-rate'),'caio',sqlite3 .Binary (b'online')))
    settle_pvp_ratings (c ,'g-rate','caio','duda','white')
check (one ("SELECT rating FROM users WHERE username='caio'")[0 ]==400 ,'G3 rating BLOB previo nao duplica (caio)')
with get_db ()as c :
    for i in range (3 ):
        c .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,status,winner,bot_seal,fen,history,turn) VALUES (?,?,?,?, 'bot','xyz','white','Z',?, '[]','b')",(f'g-seal{i }','eva','Bot: X','eva',START ))
    got =g .award_bot_seal_if_earned (c ,'eva','Z')
check (got is False ,'G6 selo status xyz nao conta')
game ('g-clean','fred','gabi',status =sqlite3 .Binary (b'active'))
with get_db ()as c :
    c .execute ("INSERT INTO ranked_queue (username,rating,time_control,status,game_id) VALUES ('fred',400,'180,2',?,?)",('matched','g-clean'))
    db_mod ._last_queue_cleanup =0 ;db_mod ._last_chat_purge =time .time ()
    cleanup_ephemeral_sessions (c ,'fred')
check (one ("SELECT COUNT(*) FROM ranked_queue WHERE username='fred'")[0 ]==1 ,'G8 cleanup nao apaga matched de jogo active BLOB')
g ._bot_thinking_leases .clear ();g ._bot_thinking_leases .update ({f'old{i }':time .monotonic ()-10 for i in range (50 )})
g ._claim_bot_thinking ('novo',ttl_seconds =20 )
check (len (g ._bot_thinking_leases )<=2 ,'G10 lease expurga expiradas (%d)'%len (g ._bot_thinking_leases ))
g ._release_bot_thinking ('novo','token129')# Beta 129: token obrigatorio
hist =[{'uci':'e2e4','san':'e4'},{'uci':'e7e5','san':'e5'}]
fen2 ='rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2'
game ('g-state','hugo','ivan',hist =hist ,fen =fen2 ,tinc =-5 ,wt =-3 ,bt =-2 )
c =client ('hugo');d =c .get ('/game/g-state/state?username=hugo').get_json ()
check (d .get ('player_has_moved')is True ,'G4 player_has_moved por paridade sem turn')
check (d .get ('time_increment')==0 and d .get ('white_time',-1 )>=0 and d .get ('black_time',-1 )>=0 ,f"G5 state clamp inc/relogios ({d .get ('time_increment')},{d .get ('white_time')},{d .get ('black_time')})")
game ('g-abort','julia','kai',hist =[{'uci':'e2e4','san':'e4'}],fen ='rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1',turn ='b')
c =client ('julia');r =c .post ('/game/g-abort/abort',json ={})
check (r .status_code ==409 ,f'G4 abort apos lance sem turn 409 ({r .status_code })')
game ('g-active','mario','lia',turn ='x',hist =[])
c =client ('lia');d =c .get ('/game/active').get_json ()
row =[x for x in d .get ('games',[])if x ['game_id']=='g-active']
check (row and row [0 ]['your_turn']is False ,f"G11 active turn x usa FEN ({row })")
game ('g-botdraw','nina','Bot: X',gtype ='bot')
c =client ('nina');r =c .post ('/game/g-botdraw/draw_offer',json ={'username':'nina','action':{'x':1 }})
check (r .status_code ==400 ,f'G11 draw_offer action dict 400 ({r .status_code })')
moves =[('g1f3','Nf3','w'),('g8f6','Nf6','b'),('f3g1','Ng1','w'),('f6g8','Ng8','b')]*2 
hist =[{'uci':u ,'san':s ,'turn':t }for u ,s ,t in moves ]
game ('g-claimdraw','otto','paula',hist =hist ,fen ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 8 5')
with get_db ()as conn :conn .execute ("UPDATE games SET takeback_requested_by='paula', draw_offered_by='paula' WHERE id='g-claimdraw'")
c =client ('otto');r =c .post ('/game/g-claimdraw/claim_draw',json ={'username':'otto'})
row =one ("SELECT status,draw_offered_by,takeback_requested_by FROM games WHERE id='g-claimdraw'")
check (r .status_code ==200 and row [1 ]is None and row [2 ]is None ,f'G11 claim_draw limpa draw+takeback ({r .status_code },{tuple (row )if row else None })')
with get_db ()as conn :
    conn .execute ("INSERT OR REPLACE INTO classic_bots (username,mode,bot_number,name_pt,name_en,name_es,name_fr,rating,style) VALUES ('rafa','blitz',99,?,?,?,?,800,'x')",(sqlite3 .Binary ('Capivara Blob'.encode ()),'x','x','x'))
c =client ('rafa');limiter ._requests .clear ()
r =c .post ('/game/create',json ={'mode':'bot','color':'white','time_control':'180,2','bot_number':99 ,'classic_mode':'blitz','rated':False })
gid =(r .get_json ()or {}).get ('game_id');brow =one ("SELECT black_user FROM games WHERE id=?",(gid ,))if gid else None 
check (r .status_code ==200 and brow and brow [0 ]=='Bot: Capivara Blob',f'G7 bot_name BLOB decodifica ({r .status_code },{brow [0 ]if brow else None })')
client ('sara');client ('teco')
with get_db ()as conn :
    for u in ['sara','teco']:
        conn .execute ("INSERT OR REPLACE INTO ranked_queue (username,rating,min_rating,max_rating,time_control,status,queued_at,heartbeat_at) VALUES (?,400,0,9999,'180,2','waiting',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)",(u ,))
        conn .execute ("INSERT OR REPLACE INTO user_presence (username,last_seen_at) VALUES (?,CURRENT_TIMESTAMP)",(u ,))
c =client ('sara');d =c .get ('/matchmaking/ranked/status').get_json ()
check (d .get ('status')=='matched',f'G1 controle pareamento normal ({d })')
# G1 reivindicacao parcial: trigger apaga a vaga do oponente no meio do UPDATE atomico
client ('vini');client ('wanda')
with get_db ()as conn :
    conn .execute ("INSERT OR REPLACE INTO ranked_queue (username,rating,min_rating,max_rating,time_control,status,queued_at,heartbeat_at) VALUES ('vini',400,0,9999,'180,2','waiting',CURRENT_TIMESTAMP,'2000-01-01 00:00:00')")
    conn .execute ("INSERT OR REPLACE INTO ranked_queue (username,rating,min_rating,max_rating,time_control,status,queued_at,heartbeat_at) VALUES ('wanda',400,0,9999,'180,2','waiting',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)")
    conn .execute ("INSERT OR REPLACE INTO user_presence (username,last_seen_at) VALUES ('vini','2000-01-01 00:00:00')")
    conn .execute ("INSERT OR REPLACE INTO user_presence (username,last_seen_at) VALUES ('wanda',CURRENT_TIMESTAMP)")
    conn .execute ("CREATE TRIGGER trg_g1 AFTER UPDATE OF status ON ranked_queue WHEN NEW.username='vini' AND NEW.status='matched' BEGIN DELETE FROM ranked_queue WHERE username='wanda'; END")
c =client ('vini');d =c .get ('/matchmaking/ranked/status').get_json ()
with get_db ()as conn :conn .execute ("DROP TRIGGER IF EXISTS trg_g1")
prow =one ("SELECT last_seen_at FROM user_presence WHERE username='vini'")
qrow =one ("SELECT status,game_id,heartbeat_at FROM ranked_queue WHERE username='vini'")
check (d .get ('status')=='waiting'and qrow and qrow [0 ]=='waiting'and qrow [1 ]is None and prow [0 ]>'2000-01-02'and qrow [2 ]>'2000-01-02',f'G1 parcial desfaz so claim, preserva presenca/heartbeat ({d },{tuple (qrow )if qrow else None },{prow [0 ]if prow else None })')
with get_db ()as conn :
    conn .execute ("INSERT INTO game_result_settlements (game_id,kind) VALUES (?,?)",(sqlite3 .Binary (b'g-miss'),sqlite3 .Binary (b'bot_missions')))
    try :out =g .update_bot_missions_for_result (conn ,'bot','uma','Bot: X',500 ,180 ,2 ,'white','checkmate',[],game_id ='g-miss')
    except TypeError :out ='typeerror'
check (out ==[],'G9/G3 bot_missions claim BLOB nao reaplica')

# --- Jogo controles/G9 ---

def game2 (gid ,w ,b ,**kw ):
    with get_db ()as c :
        c .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,status,fen,history,turn,time_initial,time_increment,white_time,black_time,last_move_time,rated,classic_mode,classic_bot_number,bot_number,bot_rating) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (gid ,w ,b ,w ,kw .get ('gtype','pvp'),kw .get ('status','active'),
        kw .get ('fen',START ),json .dumps (kw .get ('hist',[])),kw .get ('turn','w'),
        180 ,kw .get ('tinc',2 ),kw .get ('wt',180 ),180 ,time .time (),
        kw .get ('rated',0 ),kw .get ('cmode',''),kw .get ('cbot',0 ),0 ,500 ))
        # controles normais G2: moeda normal paga 1x, claim explicito 1x
ca =client ('ana2');cb =client ('bia2')
game2 ('g-normal','ana2','bia2',status ='resigned')# Beta 122: award/claim exigem partida existente
with get_db ()as c :
    check (g .award_game_coins (c ,'g-normal','ana2',30 )==30 ,'controle moeda normal paga')
    check (g .award_game_coins (c ,'g-normal','ana2',30 )==0 ,'controle moeda nao repete')
    check (g .claim_result_settlement (c ,'pvp_rating','g-normal')is True ,'controle claim explicito consome')
    check (g .claim_result_settlement (c ,'pvp_rating','g-normal')is False ,'controle claim nao repete')
    # wrapper pvp fora de rota com game_id explicito liquida; sem id nao
game2 ('g-pvp2','ana2','bia2',status ='resigned',rated =1 ,hist =[{'uci':'e2e4'}])# Beta 131
with get_db ()as c :g .update_pvp_game_ratings (c ,'ana2','bia2','white',game_id ='g-pvp2')
check (one ("SELECT COUNT(*) FROM game_rating_results WHERE game_id='g-pvp2'")[0 ]==2 ,'G2 pvp explicito fora de rota liquida')
game2 ('g-pvp3','ana2','bia2',status ='resigned',rated =1 )
r0 =one ("SELECT rating FROM users WHERE username='ana2'")[0 ]
with get_db ()as c :g .update_pvp_game_ratings (c ,'ana2','bia2','white',game_id ='')
check (one ("SELECT rating FROM users WHERE username='ana2'")[0 ]==r0 and one ("SELECT COUNT(*) FROM game_result_settlements WHERE game_id='g-pvp3'")[0 ]==0 ,'G2 pvp sem id fail-closed')
# missoes normais: claim + progresso, 2a chamada nao duplica
game2 ('g-miss2','ana2','Bot: X',gtype ='bot',status ='checkmate',fen ='rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1',hist =[{'uci':'e2e4','san':'e4','turn':'w'}],turn ='b')# Beta 135: replay legal
with get_db ()as c :out =g .update_bot_missions_for_result (c ,'bot','ana2','Bot: X',500 ,180 ,2 ,'white','checkmate',[{'uci':'e2e4','san':'e4','turn':'w'}],game_id ='g-miss2')
prog1 =one ("SELECT COALESCE(SUM(progress),0) FROM missions WHERE username='ana2'")[0 ]
with get_db ()as c :out2 =g .update_bot_missions_for_result (c ,'bot','ana2','Bot: X',500 ,180 ,2 ,'white','checkmate',[{'uci':'e2e4','san':'e4','turn':'w'}],game_id ='g-miss2')
prog2 =one ("SELECT COALESCE(SUM(progress),0) FROM missions WHERE username='ana2'")[0 ]
check (prog1 >0 and prog2 ==prog1 and out2 ==[],f'controle missoes 1x (prog {prog1 }->{prog2 })')
check (one ("SELECT COUNT(*) FROM game_result_settlements WHERE game_id='g-miss2' AND kind='bot_missions'")[0 ]==1 ,'controle claim missoes gravado apos escrita')
# G9 claim preservado quando escrita nao confirma (monkeypatch da sonda)
orig =g .update_missions_progress 
def fake_progress (conn ,*a ,**kw ):
    conn .execute ("INSERT INTO missions (username,mission_id,progress) VALUES ('bia2',999001,7)")
    kw ['_report']['exhausted']=[999001 ]
    return []
g .update_missions_progress =fake_progress 
try :
    with get_db ()as c :out =g .update_bot_missions_for_result (c ,'bot','bia2','Bot: X',500 ,180 ,2 ,'white','checkmate',[],game_id ='g-miss-exhaust')
finally :
    g .update_missions_progress =orig 
check (out ==[]and one ("SELECT COUNT(*) FROM game_result_settlements WHERE game_id='g-miss-exhaust'")[0 ]==0 ,'G9 esgotado nao consome claim')
check (one ("SELECT COUNT(*) FROM missions WHERE username='bia2' AND mission_id=999001")[0 ]==0 ,'G9 savepoint desfaz escrita parcial')
# G9 warnings unitarios (conn falso que nunca casa a guarda)
class Cur :
    def __init__ (self ):self .rowcount =0 
    def executemany (self ,*a ):return self 
    def execute (self ,sql ,p =()):
        self .sql =sql 
        if 'FROM classic_profiles'in sql :self ._row ={'rating':400 }
        elif 'FROM missions'in sql and sql .strip ().startswith ('SELECT'):self ._row ={'progress':0 ,'completed':0 }
        else :self ._row =None 
        self .rowcount =0 
        return self 
    def fetchone (self ):return self ._row 
class FakeConn :
    def cursor (self ):return Cur ()
    def execute (self ,sql ,p =()):
        cur =Cur ();return cur .execute (sql ,p )
records =[]
class H (logging .Handler ):
    def emit (self ,r ):records .append (r .getMessage ())
for name in ('capybara_game','capybara_rating'):
    lg =logging .getLogger (name );lg .addHandler (H ());lg .setLevel (logging .WARNING )
report ={}
g .update_missions_progress (FakeConn (),'fakeuser','blitz',500 ,'win','white','checkmate',[{'uci':'e2e4','san':'e4','turn':'w'}],game_id ='g-fake',_report =report )
check (bool (report .get ('exhausted'))and any ('missao'in m for m in records ),f'G9 missao esgotada avisa+report ({report },{records [-1 :]})')
class BotConn :
    def execute (self ,sql ,p =()):
        cur =Cur ()
        if sql .strip ().startswith ('SELECT'):cur ._row ={'rating':1000 };cur .rowcount =1 
        else :cur ._row =None ;cur .rowcount =0 
        return cur 
records .clear ()
rating_mod ._settle_bermuda_bot_rating (BotConn (),'fakeuser','blitz',7 ,400 ,1.0 )
check (any ('bot bermuda'in m for m in records ),f'G9 bot bermuda esgotado avisa ({records })')
# G5 move com incremento negativo nao grava relogio negativo
game2 ('g-move-neg','ana2','Bot: X',gtype ='bot',tinc =-50 ,wt =10 )
limiter ._requests .clear ();r =ca .post ('/game/g-move-neg/move',json ={'username':'ana2','move':'e2e4'})
row =one ("SELECT white_time,black_time,history FROM games WHERE id='g-move-neg'")
check (r .status_code ==200 and row [0 ]>=0 and row [1 ]>=0 ,f'G5 move inc negativo relogio >=0 ({r .status_code },{row [0 ]},{row [1 ]})')
# G11 controle: cancel vs bot segue 200 recusa; offer pvp ok
game2 ('g-botcancel','ana2','Bot: X',gtype ='bot')
limiter ._requests .clear ();r =ca .post ('/game/g-botcancel/draw_offer',json ={'username':'ana2','action':'cancel'})
check (r .status_code ==200 ,'controle draw cancel vs bot 200')
game2 ('g-pvpoffer','ana2','bia2')
limiter ._requests .clear ();r =ca .post ('/game/g-pvpoffer/draw_offer',json ={'username':'ana2','action':'offer'})
check (r .status_code ==200 and one ("SELECT draw_offered_by FROM games WHERE id='g-pvpoffer'")[0 ]=='ana2','controle draw offer pvp')
# G8 waiting BLOB vencido limpa; matched active normal preserva
with get_db ()as c :
    c .execute ("INSERT INTO ranked_queue (username,rating,time_control,status,queued_at,heartbeat_at) VALUES ('fantasma',400,'180,2',?,'2000-01-01 00:00:00','2000-01-01 00:00:00')",(sqlite3 .Binary (b'waiting'),))
    db_mod ._last_queue_cleanup =0 ;db_mod ._last_chat_purge =time .time ()
    db_mod .cleanup_ephemeral_sessions (c ,'ana2')
check (one ("SELECT COUNT(*) FROM ranked_queue WHERE username='fantasma'")[0 ]==0 ,'G8 waiting BLOB vencido limpa')
# G10 teto
g ._bot_thinking_leases .clear ();now =time .monotonic ()
g ._bot_thinking_leases .update ({f'k{i }':now +100 +i for i in range (600 )})
g ._claim_bot_thinking ('novo2',ttl_seconds =20 )
check (len (g ._bot_thinking_leases )<=513 ,f'G10 teto lease ({len (g ._bot_thinking_leases )})')
g ._bot_thinking_leases .clear ()
# G6 controle selo finished conta
cc =client ('caio2')
with get_db ()as c :
    for i in range (3 ):
        c .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,status,winner,bot_seal,fen,history,turn) VALUES (?,?,?,?, 'bot','finished','white','C',?, ?, 'w')",(f'g-sealok{i }','caio2','Bot: X','caio2','r1bqk2r/1pppbppp/p1n2n2/4p3/B3P3/5N2/PPPP1PPP/RNBQ1RK1 w kq - 4 6','[{"uci": "e2e4"}, {"uci": "e7e5"}, {"uci": "g1f3"}, {"uci": "b8c6"}, {"uci": "f1b5"}, {"uci": "a7a6"}, {"uci": "b5a4"}, {"uci": "g8f6"}, {"uci": "e1g1"}, {"uci": "f8e7"}]'))# Beta 141: selo exige 10 meios-lances
    c .execute ("UPDATE games SET updated_at = datetime('now', '-1 day') WHERE id = 'g-sealok2'")# Beta 289 (500#127): 2 vitorias/dia
    check (g .award_bot_seal_if_earned (c ,'caio2','C')is True ,'controle selo finished conta')

    # --- Social/user/auth (S1-S14) ---

PW ='Trilha!987'
def reg (u ):
    limiter ._requests .clear ();c =app .test_client ();c .get ('/auth/config')
    r =c .post ('/register',json ={'username':u ,'password':PW })
    limiter ._requests .clear ()
    assert r .status_code ==200 ,(u ,r .status_code ,r .get_json ())
    return c 
def sql (q_ ,p =()):
    with get_db ()as conn :
        return conn .execute (q_ ,p ).fetchall ()
def one_s (q_ ,p =()):
    r =sql (q_ ,p );return r [0 ][0 ]if r else None 
B =sqlite3 .Binary 
now =datetime .datetime .utcnow ();fmt ='%Y-%m-%d %H:%M:%S'
ana =reg ('ana116');bob =reg ('bob116');cid =reg ('cid116')
sql ("UPDATE users SET coins=20000")

sos =b'\xff\xda'+(8 ).to_bytes (2 ,'big')+b'\x01\x01\x00\x00\x3f\x00'
jpg =b'\xff\xd8'+sos +b'\x11\xff\x00\x22\xff\xd0\x33'+b'\xff\xd9'+b'EXIFGPS'+b'\xff\xd9'
out =_strip_jpeg_exif (jpg )
check (out .endswith (b'\x33\xff\xd9')and b'EXIF'not in out ,'S14 corta no 1o EOI real (FF00/RST)')
prog =(b'\xff\xd8'+sos +b'\x11\xff\x00'+b'\xff\xc4'+(6 ).to_bytes (2 ,'big')+b'abcd'
+sos +b'\x44'+b'\xff\xd9'+b'LIXO')
out2 =_strip_jpeg_exif (prog )
check (out2 .endswith (b'\x44\xff\xd9')and b'LIXO'not in out2 and b'\xff\xc4'in out2 ,
'S14 progressivo preservado, trailing cortado')
check (_strip_jpeg_exif (b'\xff\xd8'+sos +b'\x11\xff\xff\xd9XYZ').endswith (b'\xff\xff\xd9'),
'S14 padding FFFF antes do EOI')
check (_club_is_muted ({'muted_until':B ((now +datetime .timedelta (hours =1 )).strftime (fmt ).encode ())}),
'S6 muted_until BLOB futuro silencia')
check (not _club_is_muted ({'muted_until':B (b'zzz')}),'S6 muted_until lixo nao silencia')

tok =issue_remember_token ('ana116')
check (authenticate_remember_token (tok )=='ana116','S1 token valido autentica (controle)')
sql ("UPDATE auth_sessions SET expires_at=? WHERE token_hash=?",
(B (b'zzz'),hashlib .sha256 (tok .encode ()).hexdigest ()))
check (authenticate_remember_token (tok )is None ,"S1 expires_at BLOB 'zzz' nao autentica")
check (one_s ("SELECT COUNT(*) FROM auth_sessions WHERE CAST(expires_at AS TEXT)='zzz'")==0 ,'S1 sessao ilegivel apagada')
tok =issue_remember_token ('ana116')
sql ("UPDATE auth_sessions SET expires_at=? WHERE username='ana116'",
(B ((now +datetime .timedelta (days =2 )).strftime (fmt ).encode ()),))
check (authenticate_remember_token (tok )=='ana116','S1 expires_at BLOB data valida autentica')
sql ("UPDATE auth_sessions SET expires_at='2999-01-01 00:00:00' WHERE username='ana116'")
check (authenticate_remember_token (tok )is None ,'S1 expires_at absurdo nao autentica')
tok =issue_remember_token ('ana116')
sql ("UPDATE auth_sessions SET username=? WHERE username='ana116'",(B (b'ana116'),))
revoke_user_sessions ('ana116')
check (one_s ("SELECT COUNT(*) FROM auth_sessions WHERE CAST(username AS TEXT)='ana116'")==0 ,'S1 revoke_user_sessions alcanca BLOB')
# Beta 142 (500#23): revogar sessoes mata tambem o cookie de sessao; reloga p/ seguir.
limiter ._requests .clear ();ana .post ('/login',json ={'username':'ana116','password':PW });limiter ._requests .clear ()
tok =issue_remember_token ('bob116')
sql ("UPDATE auth_sessions SET username=?, rotated_at=CURRENT_TIMESTAMP WHERE username='bob116'",(B (b'bob116'),))
revoke_rotated_predecessors ('bob116')
check (one_s ("SELECT COUNT(*) FROM auth_sessions WHERE CAST(username AS TEXT)='bob116' AND rotated_at IS NOT NULL")==0 ,
'S1 revoke_rotated_predecessors alcanca BLOB')
# Beta 142 (500#23): idem p/ bob (a poda acima apagou a familia dele); reloga.
limiter ._requests .clear ();bob .post ('/login',json ={'username':'bob116','password':PW });limiter ._requests .clear ()

sql ("UPDATE users SET google_sub='sub1', username=? WHERE username='cid116'",(B (b'cid116'),))
with get_db ()as conn :
    check (google_account_is_linked (conn ,'cid116'),'S13 google_account_is_linked casa BLOB')
r =ana .get ('/players/cid116')
check (r .status_code ==200 ,f'S12 perfil username BLOB nao e 404 ({r .status_code })')

sql ("INSERT INTO gift_requests (sender, recipient, item_id, item_price, fee) VALUES ('bob116','ana116',?,60,50)",
(B (b'frame_oak'),))
gid =one_s ("SELECT MAX(id) FROM gift_requests")
limiter ._requests .clear ()
r =ana .post ('/gifts/respond',json ={'gift_id':gid ,'accept':True })
check (r .status_code ==200 and 'frame_oak'in one_s ("SELECT inventory FROM users WHERE username='ana116'"),
f'S2 item_id BLOB aceito sem 500 ({r .status_code })')
bob_coins =one_s ("SELECT coins FROM users WHERE username='bob116'")
sql ("INSERT INTO gift_requests (sender, recipient, item_id, item_price, fee) VALUES ('bob116','ana116','item_fantasma',60,50)")
gid =one_s ("SELECT MAX(id) FROM gift_requests")
limiter ._requests .clear ()
r =ana .post ('/gifts/respond',json ={'gift_id':gid ,'accept':True })
check (r .status_code ==409 and 'item_fantasma'not in one_s ("SELECT inventory FROM users WHERE username='ana116'")
and one_s ("SELECT coins FROM users WHERE username='bob116'")==bob_coins +110 
and one_s ("SELECT status FROM gift_requests WHERE id=?",(gid ,))=='declined',
f'S2 item desconhecido recusado+estornado ({r .status_code })')

sql ("INSERT INTO friend_requests (sender, recipient, status) VALUES ('bob116','ana116',?)",(B (b'pending'),))
sql ("INSERT INTO rematch_requests (requester, opponent, status, game_id) VALUES ('bob116','ana116',?,'g0')",(B (b'pending'),))
sql ("INSERT INTO direct_challenges (sender, recipient, status, time_control) VALUES ('bob116','ana116',?,'180,2')",
(B (b'pending'),))
limiter ._requests .clear ()
j =ana .get ('/notifications').get_json ()
check (any (n .get ('sender')=='bob116'for n in j ['notifications'])
and any (n .get ('requester')=='bob116'for n in j ['rematches']),
'S12 notificacoes status BLOB visiveis')
limiter ._requests .clear ()
check (len (ana .get ('/challenges/direct').get_json ()['incoming'])==1 ,
'S12 desafio direto status BLOB visivel')
sql ("INSERT INTO games (id, white_user, black_user, creator_user, status, winner, fen, history) "
"VALUES ('gblob116','ana116','bob116','ana116',?,'white','x','[]')",(B (b'active'),))
limiter ._requests .clear ()
j =ana .get ('/players/ana116').get_json ()
check (all (g ['id']!='gblob116'for g in j ['history'])and j ['stats']['played']==0 ,
'S12 partida active BLOB fora do historico/stats')

limiter ._requests .clear ()
r =ana .post ('/clubs/create',json ={'name':'Clube116','description':'','badge_id':1 ,'privacy':'public'})
check (r .status_code ==200 ,f'cria clube ({r .status_code } {r .get_json ()})')
club =one_s ("SELECT id FROM clubs WHERE name='Clube116'")
limiter ._requests .clear ()
r =bob .post ('/clubs/create',json ={'name':'clube116','description':'','badge_id':1 ,'privacy':'public'})
check (r .status_code ==409 ,'S3 nome duplicado segue 409')

xp0 =one_s ("SELECT xp FROM clubs WHERE id=?",(club ,))
sql ("INSERT INTO club_events (club_id, actor, kind) VALUES (?,?,?)",(club ,B (b'bob116'),B (b'join')))
limiter ._requests .clear ()
r =bob .post ('/clubs/join',json ={'club_id':club })
check (r .status_code ==200 and one_s ("SELECT xp FROM clubs WHERE id=?",(club ,))==xp0 ,
'S5 XP entrada nao repete actor/kind BLOB')
sql ("INSERT INTO club_events (club_id, actor, kind) VALUES (?,'ana116',?)",(club ,B (b'poll')))
limiter ._requests .clear ()
r =ana .post (f'/clubs/{club }/polls',json ={'question':'Q1?','options':['a','b']})
check (r .status_code ==200 and one_s ("SELECT xp FROM clubs WHERE id=?",(club ,))==xp0 ,
'S5 XP diario nao repete kind BLOB')
sql ("INSERT INTO club_events (club_id, actor, kind) VALUES (?,?,?)",(club ,B (b'ana116'),B (b'checkin')))
limiter ._requests .clear ()
r =ana .post (f'/clubs/{club }/checkin',json ={})
check (r .status_code ==409 ,f'S5 checkin nao repete BLOB ({r .status_code })')
week =_club_week_key (now )
sql ("UPDATE clubs SET weekly_goal=1, goal_claimed_week=? WHERE id=?",(B (week .encode ()),club ))
sql ("INSERT INTO games (id, white_user, black_user, creator_user, game_type, status, winner, fen, history, updated_at) "
"VALUES ('gweek116','ana116','bob116','ana116','pvp','finished','white','x','[]',CURRENT_TIMESTAMP)")
limiter ._requests .clear ()
r =ana .post (f'/clubs/{club }/goal/claim',json ={})
check (r .status_code ==409 ,f'S5 meta nao resgata 2x BLOB ({r .status_code })')
limiter ._requests .clear ()
check (ana .get (f'/clubs/{club }').get_json ()['extra']['goal_claimed']is True ,'S5 payload goal_claimed BLOB')

sql ("INSERT INTO club_polls (club_id, question, options, created_by, status, created_at) "
"VALUES (?,'Futura?','[\"a\",\"b\"]','ana116','open',?)",
(club ,(now +datetime .timedelta (days =10 )).strftime (fmt )))
poll_future =one_s ("SELECT MAX(id) FROM club_polls")
limiter ._requests .clear ()
polls ={p ['id']:p for p in ana .get (f'/clubs/{club }').get_json ()['extra']['polls']}
check (polls [poll_future ]['status']=='closed','S7 payload enquete futura encerrada')
limiter ._requests .clear ()
r =ana .post (f'/clubs/{club }/polls/{poll_future }/vote',json ={'option_index':0 })
check (r .status_code ==400 and one_s ("SELECT status FROM club_polls WHERE id=?",(poll_future ,))=='closed',
'S7 voto enquete futura recusado e encerra')
sql ("INSERT INTO club_calendar_events (club_id, title, starts_at, created_by) VALUES (?,'Lixo','zzz','ana116')",(club ,))
ev =one_s ("SELECT MAX(id) FROM club_calendar_events")
limiter ._requests .clear ()
r =ana .post (f'/clubs/{club }/events/{ev }/rsvp',json ={'going':True })
check (r .status_code ==400 ,f"S7 RSVP starts_at 'zzz' recusado ({r .status_code })")
sql ("INSERT INTO club_calendar_events (club_id, title, starts_at, created_by) VALUES (?,'Ok',?,'ana116')",
(club ,B ((now +datetime .timedelta (days =1 )).strftime (fmt ).encode ())))
ev =one_s ("SELECT MAX(id) FROM club_calendar_events")
limiter ._requests .clear ()
r =ana .post (f'/clubs/{club }/events/{ev }/rsvp',json ={'going':True })
check (r .status_code ==200 ,'S7 RSVP starts_at BLOB futuro aceito')

limiter ._requests .clear ()
r =bob .post ('/clubs/create',json ={'name':'Rival116','description':'','badge_id':1 ,'privacy':'public'})
club2 =one_s ("SELECT id FROM clubs WHERE name='Rival116'")
sql ("INSERT INTO club_wars (club_a, club_b, status, created_by, winner_club_id, finished_at) "
"VALUES (?,?,'finished','ana116',?,?)",
(club ,club2 ,club ,(now +datetime .timedelta (days =10 )).strftime (fmt )))
sql ("INSERT INTO club_wars (club_a, club_b, status, created_by, starts_at, ends_at) "
"VALUES (?,?,'active','ana116',?,?)",
(club ,club2 ,(now -datetime .timedelta (days =2 )).strftime (fmt ),
(now -datetime .timedelta (hours =1 )).strftime (fmt )))
war =one_s ("SELECT MAX(id) FROM club_wars")
for i in range (2 ):
    sql ("INSERT INTO club_war_games (war_id, game_id, points_a, points_b, white_user, black_user, winner) "
    "VALUES (?,?,1,0,'ana116','bob116','white')",(war ,f'wg{i }116'))
limiter ._requests .clear ()
j =ana .get (f'/clubs/{club }').get_json ()
check (one_s ("SELECT status FROM club_wars WHERE id=?",(war ,))=='finished'
and one_s ("SELECT trophies FROM clubs WHERE id=?",(club ,))==1 ,
'S8+S4 guerra encerra e trofeu pago apesar de finished_at futuro')
check (j ['extra']['trophies']==1 
and any (a ['key']=='trophy1'and a ['unlocked']for a in j ['extra']['achievements']),
'S4 payload trophies/conquista atualizados no mesmo GET')
sql ("UPDATE club_wars SET finished_at=? WHERE id=?",
((now -datetime .timedelta (days =2 )).strftime (fmt ),war ))
limiter ._requests .clear ()
r =ana .post (f'/clubs/{club }/wars',json ={'opponent_club_id':club2 ,'duration_hours':24 })
check (r .status_code ==200 ,f'S8 cooldown finished_at futuro nao bloqueia ({r .status_code } {r .get_json ()})')

sql ("INSERT INTO promo_redemptions (code, username) VALUES (?,?)",(B (b'capybara123'),B (b'ana116')))
coins0 =one_s ("SELECT coins FROM users WHERE username='ana116'")
limiter ._requests .clear ()
r =ana .post ('/redeem_promo',json ={'code':'capybara123'})
check (r .status_code ==400 and one_s ("SELECT coins FROM users WHERE username='ana116'")==coins0 ,
f'S11 promo BLOB barra resgate duplo ({r .status_code })')

themes =_study_puzzle_themes ();pid ,theme =next (iter (themes .items ()))
sql ("INSERT INTO study_solved (username, puzzle_id, theme) VALUES (?,?,?)",
(B (b'bob116'),B (pid .encode ()),B (theme .encode ())))
limiter ._requests .clear ()
r =bob .post ('/studies/progress',json ={'solved_ids':[pid ]});j =r .get_json ()
check (r .status_code ==200 and j ['solved']==1 and j ['by_theme'][theme ]==1 ,
f'S10 puzzle BLOB conta 1x ({r .status_code } {j })')

dan =reg ('dan116')
sql ("UPDATE users SET coins=20000 WHERE username='dan116'")
limiter ._requests .clear ()
dan .post ('/clubs/create',json ={'name':'ClubeDan','description':'','badge_id':1 ,'privacy':'public'})
dclub =one_s ("SELECT id FROM clubs WHERE name='ClubeDan'")
sql ("UPDATE clubs SET leader=?, founder=?, featured_member=? WHERE id=?",
(B (b'dan116'),B (b'dan116'),B (b'dan116'),dclub ))
sql ("UPDATE club_members SET username=? WHERE club_id=?",(B (b'dan116'),dclub ))
sql ("INSERT INTO club_polls (club_id, question, options, created_by) VALUES (?,'Q','[\"a\",\"b\"]',?)",
(dclub ,B (b'dan116')))
sql ("INSERT INTO club_bans (club_id, username, banned_by) VALUES (?,'alguem',?)",(dclub ,B (b'dan116')))
sql ("INSERT INTO games (id, white_user, black_user, creator_user, status, fen, history) "
"VALUES ('gdan116',?,'ana116',?,'active','x','[]')",(B (b'dan116'),B (b'dan116')))
sql ("INSERT INTO promo_redemptions (code, username) VALUES ('capybara123',?)",(B (b'dan116'),))
limiter ._requests .clear ()
r =dan .post ('/account/delete',json ={'confirmation':'dan116','password':PW })
check (r .status_code ==200 ,f'delete ok ({r .status_code } {r .get_json ()})')
check (one_s ("SELECT COUNT(*) FROM clubs WHERE id=?",(dclub ,))==0 ,'S9 delete apaga clube leader BLOB')
check (one_s ("SELECT white_user FROM games WHERE id='gdan116'")=='Conta excluída'
and one_s ("SELECT status FROM games WHERE id='gdan116'")=='aborted',
'S9 delete anonimiza/aborta jogo BLOB')
check (one_s ("SELECT COUNT(*) FROM promo_redemptions WHERE CAST(username AS TEXT)='dan116'")==0 ,
'S9 delete anonimiza promo BLOB')

eve =reg ('eve116')
sql ("UPDATE users SET coins=20000 WHERE username='eve116'")
limiter ._requests .clear ()
eve .post ('/clubs/create',json ={'name':'ClubeEve','description':'','badge_id':1 ,'privacy':'public'})
eclub =one_s ("SELECT id FROM clubs WHERE name='ClubeEve'")
sql ("INSERT INTO club_members (club_id, username, role) VALUES (?,'ana116','vice')",(eclub ,))
sql ("UPDATE clubs SET leader=? WHERE id=?",(B (b'eve116'),eclub ))
sql ("UPDATE club_members SET username=? WHERE club_id=? AND username='eve116'",(B (b'eve116'),eclub ))
limiter ._requests .clear ()
r =eve .post ('/account/reset',json ={'confirmation':'RESET_ACCOUNT','password':PW })
check (r .status_code ==200 and one_s ("SELECT leader FROM clubs WHERE id=?",(eclub ,))=='ana116'
and one_s ("SELECT COUNT(*) FROM club_members WHERE club_id=? AND CAST(username AS TEXT)='eve116'",(eclub ,))==0 ,
f'S9 reset leader/membro BLOB sucessao+saida ({r .status_code })')

import blueprints .social as social_mod 
orig =social_mod ._club_event 
social_mod ._club_event =lambda *a ,**k :(_ for _ in ()).throw (RuntimeError ('banco fora'))
app .testing =False 
try :
    limiter ._requests .clear ()
    r =ana .post ('/clubs/create',json ={'name':'ClubeErro','description':'','badge_id':1 ,'privacy':'public'})
    check (r .status_code ==500 ,f'S3 erro nao-integridade 500 nao 409 ({r .status_code })')
finally :
    social_mod ._club_event =orig ;app .testing =True 


print ('FALHAS:',errors if errors else 'nenhuma')
sys .exit (1 if errors else 0 )
