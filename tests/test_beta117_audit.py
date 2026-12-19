"""Beta 117 (revisão contínua 15 min): 3 auditorias somente-leitura.

Jogo: claim de liquidação não queima sem registro (#42 parcial),
terminal liquida pelo tabuleiro em claim_timeout/move, abort só de
jogador e sem escapar da bandeira, fila/perfis/missões/games.id em
BLOB, resgate do bot com turn corrompido, lease com token (#48
parcial), anti-farm só com UCI válido, award com CAST/rowcount,
game_type BLOB no claim_draw, takeback PvP assisted.
Social/user/auth: cura de clubes no boot com CAST, amizade/clube em
BLOB, WebP whitelist, JPEG com dois SOF, follow/settings tipos,
país ISO/q válido, display duplicado, enquete corrompida, perfil
whitelist, auth_time futuro, throttle casefold (500#17), desafios
novos primeiro (500#246), remover amigo cancela pendente (500#254),
silenciado não curte, girar convite cancela pendentes (500#289),
is_admin fonte única (300#160).
Frontend: mapa reverso anti-envenenamento do cache de tradução,
showTranslated nos modais, aria/title/alt, Estudos refreshLanguage,
travas findClassicMatch/claim/avatar/clube, escapes/safeId, guards
de payload de clube, picker/stats/Ilimitado localizados.

Rode contra banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta118.db python3 tests/test_beta118_audit.py
"""
import json ,os ,shutil ,sqlite3 ,subprocess ,sys ,time 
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
check (f'shell-{SW_V}'in read ('static','sw.js')and f'?v={ASSET_V}'in tpl ,'SW/assets beta118')
check ('body.beta-focus #connection-toast'in tpl ,'regra CSS do Gabriel preservada')
for marker in ('function reversePhrase','function showTranslated',
"showTranslated('gift-modal')","showTranslated('promotion-modal')",
'refreshLanguage','classicMatchBusy','missionClaimBusy',
'avatarSeq','loadClubSeq','safeId(rematch.id)','safeId(gift.id)'):
    check (marker in tpl ,f'frontend {marker }')
check ('refreshLanguage'in read ('static','capybara-studies.js'),'Estudos refreshLanguage')
check (tpl .count ('data-no-translate data-no-translate')==0 
and 'data-no-translate></div>'in tpl ,'sem atributo duplicado')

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
// mapa reverso: extrai dicionarios + helpers e simula no envenenado
const lines=html.split('\n');
const find=(re,from=0)=>{for(let i=from;i<lines.length;i++)if(re.test(lines[i]))return i+1;throw new Error(String(re))};
const seg=(a,b)=>lines.slice(a-1,b).join('\n');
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
const revStart=find(/function reversePhrase/);  // Beta 293: _reversePhrases mudou p/ bloco i18n
const transStart=find(/function translateStaticPage/);
const missionFn=find(/function localizeMissionTitle/);
let code="let currentLanguage='en'; let _reversePhrases=null;\n"+dictCode+"\n"+seg(revStart,transStart-2)
 +";globalThis.__x={reversePhrase,knownPhrasePT,featurePhrases};";
eval(code);
const x=globalThis.__x;
ok(x.reversePhrase('Start Game vs Bot')!==null || x.reversePhrase('Missions')!==null,
   'mapa reverso recupera PT de traducao');
ok(x.knownPhrasePT('Missões')===true,'frase PT conhecida');
const stats='{played} partidas · {wins} vitórias · {draws} empates · {losses} derrotas';
ok(!!x.featurePhrases.en[stats] && !!x.featurePhrases.hi[stats],'stats perfil 6 idiomas');
ok(!!x.featurePhrases.en['Você está silenciado neste clube.'],'silenciado traduzido');
process.exit(fails?1:0);
"""
    proc =subprocess .run ([node ,'-e',script ],cwd =ROOT ,capture_output =True ,text =True ,timeout =120 )
    print (proc .stdout ,end ='')
    if proc .stderr :print (proc .stderr ,end ='')
    check (proc .returncode ==0 ,'prova Node frontend')

import xadrez 
from _csrf_client import install 
from core .db import get_db ,init_db 
from core .security import limiter ,LoginThrottle ,country_from_accept_language 
from blueprints .auth import is_user_admin 
from blueprints .user import _strip_webp_metadata ,_avatar_dimensions 
import blueprints .game as g 
app =install (xadrez .app );app .testing =True 
START ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
STALEMATE ='7k/5Q2/6K1/8/8/8/8/8 b - - 0 1'
def user (u ,coins =100 ,rating =400 ):
    with get_db ()as c :
        c .execute ("INSERT OR REPLACE INTO users (username,password,coins,rating,calibrated,google_sub) VALUES (?,?,?,?,1,?)",
        (u ,'x',coins ,rating ,'g-'+u ))
clients ={}
def client (u ):
    if u in clients :
        limiter ._requests .clear ();return clients [u ]
    with get_db ()as conn :
        conn .execute ("DELETE FROM users WHERE CAST(username AS TEXT)=?",(u ,))
    c =app .test_client ();c .get ('/auth/config');limiter ._requests .clear ()
    r =c .post ('/register',json ={'username':u ,'password':'Trilha!987'})
    assert r .status_code ==200 ,(u ,r .status_code ,r .get_json ())
    with get_db ()as conn :
        conn .execute ("UPDATE users SET google_sub=? WHERE username=?",('g-'+u ,u ))
    clients [u ]=c ;limiter ._requests .clear ();return c 
def game (gid ,w ,b ,status ='active',gtype ='pvp',hist =None ,fen =START ,turn ='w',
ti =180 ,tinc =2 ,wt =180 ,bt =180 ,winner =None ,rated =0 ,last =None ):
    with get_db ()as c :
        c .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,status,winner,fen,history,turn,time_initial,time_increment,white_time,black_time,last_move_time,rated) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (gid ,w ,b ,w if isinstance (w ,str )else 'x',gtype ,status ,winner ,fen ,
        json .dumps (hist or []),turn ,ti ,tinc ,wt ,bt ,
        time .time ()if last is None else last ,rated ))
def q (sql ,p =()):
    with get_db ()as c :return c .execute (sql ,p ).fetchall ()
def one (sql ,p =()):
    r =q (sql ,p );return r [0 ]if r else None 

    # --- Jogo ---
for u in ['ana','bia','caio','duda','eva','fred','gabi','hugo','ivan','julia','kai','lia','mario']:
    user (u )
    # claim nao queima com winner invalido; retry valido liquida
game ('g-claim','ana','bia',status ='checkmate',winner ='white',rated =1 )
with get_db ()as c :
    g .update_pvp_game_ratings (c ,'ana','bia','xyz',game_id ='g-claim')
check (one ("SELECT COUNT(*) FROM game_result_settlements WHERE game_id='g-claim'")[0 ]==0 ,
'G1 winner invalido nao consome claim')
with get_db ()as c :
    g .update_pvp_game_ratings (c ,'ana','fantasma','white',game_id ='g-claim')
check (one ("SELECT COUNT(*) FROM game_result_settlements WHERE game_id='g-claim'")[0 ]==0 ,
'G1 conta inexistente nao queima claim')
with get_db ()as c :
    g .update_pvp_game_ratings (c ,'ana','bia','white',game_id ='g-claim')
check (one ("SELECT rating FROM users WHERE username='ana'")[0 ]!=400 ,
'G1 retry valido liquida rating')
# terminal em claim_timeout: afogamento nao vira vitoria por tempo
game ('g-term','caio','duda',fen =STALEMATE ,turn ='b',bt =1 ,last =time .time ()-60 )
c =client ('caio');r =c .post ('/game/g-term/claim_timeout',json ={'username':'caio'})
row =one ("SELECT status,winner FROM games WHERE id='g-term'")
check (row [0 ]!='timeout'and row [1 ]=='draw',f'G2 claim_timeout terminal draw ({tuple (row )})')
# abort terceiro + bandeira
game ('g-abort3','eva','fred',hist =[{'uci':'e2e4','san':'e4'},{'uci':'e7e5','san':'e5'}])
with get_db ()as c :
    c .execute ("UPDATE games SET creator_user='gabi' WHERE id='g-abort3'")
c =client ('gabi');r =c .post ('/game/g-abort3/abort',json ={})
check (r .status_code ==403 ,f'G3 criador terceiro nao aborta ({r .status_code })')
game ('g-abortflag','hugo','ivan',wt =1 ,last =time .time ()-60 ,rated =1 )
c =client ('hugo');r =c .post ('/game/g-abortflag/abort',json ={})
row =one ("SELECT status FROM games WHERE id='g-abortflag'")
check (row [0 ]=='timeout',f'G3 abort com bandeira liquida timeout ({row [0 ]})')
# games.id BLOB
game (sqlite3 .Binary (b'g-blobid'),'julia','kai')
c =client ('julia');r =c .get ('/game/g-blobid/state?username=julia')
check (r .status_code ==200 ,f'G6 state id BLOB 200 ({r .status_code })')
# lease token
g ._bot_thinking_leases .clear ()
# Beta 137: ttl e clampado p/ >=1s; expira a lease na mao (mesmo token)
t1 =g ._claim_bot_thinking ('lease1',ttl_seconds =60 )
g ._bot_thinking_leases ['lease1']=(0.0 ,t1 )
t2 =g ._claim_bot_thinking ('lease1',ttl_seconds =60 )
g ._release_bot_thinking ('lease1',t1 )
check (g ._claim_bot_thinking ('lease1',ttl_seconds =60 )is False ,
'G8 release do dono antigo nao apaga lease nova')
g ._release_bot_thinking ('lease1',t2 )
# anti-farm dict vazio + award BLOB
game ('g-farm','lia','mario',status ='resigned',winner ='white',hist =[{}]*10 )
with get_db ()as c :
    paid =g .award_pvp_coins (c ,'g-farm','lia','mario','white',180 ,2 ,'lia')
check (paid ==0 ,'G9 historico [{}]*10 nao paga')
game ('g-award','lia','mario',status ='resigned',winner ='white',
hist =[{'uci':'e2e4','san':'e4'}]*10 )
with get_db ()as c :
    c .execute ("UPDATE users SET username=? WHERE username='lia'",(sqlite3 .Binary (b'lia'),))
    paid =g .award_game_coins (c ,'g-award','lia',30 )
    coins =c .execute ("SELECT coins FROM users WHERE CAST(username AS TEXT)='lia'").fetchone ()[0 ]
    c .execute ("UPDATE users SET username='lia' WHERE CAST(username AS TEXT)='lia'")
check (paid ==30 and coins ==130 ,f'G9 award username BLOB paga ({paid },{coins })')
# selo sem historico
for i in range (3 ):
    game (f'g-seal{i }','eva','Bot: X',gtype ='bot',status ='checkmate',winner ='white',hist =[])
    with get_db ()as c :
        c .execute ("UPDATE games SET bot_seal='Z' WHERE id=?",(f'g-seal{i }',))
with get_db ()as c :
    got =g .award_bot_seal_if_earned (c ,'eva','Z')
check (got is False ,'G9 selo sem lances validos nao concede')
# takeback PvP assisted
hist =[{'uci':'e2e4','san':'e4','turn':'w'},{'uci':'e7e5','san':'e5','turn':'b'}]
game ('g-tb','ana','bia',hist =hist ,fen ='rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2')
with get_db ()as c :
    c .execute ("UPDATE games SET takeback_requested_by='ana' WHERE id='g-tb'")
c =client ('bia');r =c .post ('/game/g-tb/takeback',json ={'username':'bia','action':'accept'})
row =one ("SELECT assisted FROM games WHERE id='g-tb'")
check (r .status_code ==200 and row [0 ]==1 ,f'G12 takeback PvP assisted ({r .status_code },{row [0 ]})')
# perfil Bermuda BLOB nao duplica
user ('nina')
with get_db ()as c :
    c .execute ("INSERT INTO classic_profiles (username,mode,rating,games_played) VALUES (?,?,2000,9)",
    (sqlite3 .Binary (b'nina'),'blitz'))
    from core .rating import ensure_bermuda_profiles 
    from core .constants import CLASSIC_MODES 
    ensure_bermuda_profiles (c ,'nina',CLASSIC_MODES )
rows =q ("SELECT rating FROM classic_profiles WHERE CAST(username AS TEXT)='nina' AND CAST(mode AS TEXT)='blitz'")
check (len (rows )==1 and rows [0 ][0 ]==2000 ,f'G5 perfil BLOB unico preservado ({[tuple (r )for r in rows ]})')

# --- Social/user/auth ---
# amizade BLOB
user ('otto');user ('paula')
with get_db ()as c :
    c .execute ("INSERT INTO friend_requests (sender,recipient,status) VALUES (?,?, 'accepted')",
    (sqlite3 .Binary (b'otto'),'paula'))
c =client ('paula');d =c .get ('/friends').get_json ()
names =d .get ('friends',[])if isinstance (d ,dict )else []
check ('otto'in names ,f'S2 amizade BLOB visivel ({names })')
# boot nao apaga membro BLOB
user ('queila');user ('rafa')
with get_db ()as c :
    cur =c .execute ("INSERT INTO clubs (name,leader,privacy) VALUES ('Clube117','queila','public')")
    club_id =cur .lastrowid 
    c .execute ("INSERT INTO club_members (club_id,username,role) VALUES (?,?,?)",
    (club_id ,sqlite3 .Binary (b'queila'),sqlite3 .Binary (b'leader')))
    c .execute ("INSERT INTO club_members (club_id,username,role) VALUES (?,?,?)",
    (club_id ,'rafa',sqlite3 .Binary (b'vice')))
init_db ()
rows =q ("SELECT CAST(username AS TEXT),CAST(role AS TEXT) FROM club_members WHERE club_id=? ORDER BY username",(club_id ,))
check (len (rows )==2 and ('queila','leader')in [tuple (r )for r in rows ]
and ('rafa','vice')in [tuple (r )for r in rows ],
f'S1 boot preserva membro/vice BLOB ({[tuple (r )for r in rows ]})')
# WebP whitelist + JPEG dois SOF
def webp_chunk (t ,data ):
    return t +len (data ).to_bytes (4 ,'little')+data +(b'\x00'if len (data )%2 else b'')
body =b'WEBP'+webp_chunk (b'VP8L',b'\x2f\x00\x00\x00\x00')+webp_chunk (b'GPSX',b'lat=-23.5')
raw =b'RIFF'+len (body ).to_bytes (4 ,'little')+body 
clean =_strip_webp_metadata (raw )
check (b'GPSX'not in clean and b'lat='not in clean ,'S6 WebP chunk desconhecido removido')
def jpeg_sof (w ,h ):
    return b'\xff\xc0'+(11 ).to_bytes (2 ,'big')+b'\x08'+h .to_bytes (2 ,'big')+w .to_bytes (2 ,'big')+b'\x01\x01\x11\x00'
jpeg =b'\xff\xd8'+jpeg_sof (10 ,10 )+jpeg_sof (8000 ,8000 )+b'\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00\xfb\xff\xd9'
check (_avatar_dimensions ('jpeg',jpeg )is None ,'S7 JPEG dois SOF recusado')
jpeg1 =b'\xff\xd8'+jpeg_sof (10 ,10 )+b'\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00\xfb\xff\xd9'
check (_avatar_dimensions ('jpeg',jpeg1 )==(10 ,10 ),'S7 JPEG um SOF ok (controle)')
# pais/throttle/is_admin
check (country_from_accept_language ('pt-XX;q=inf,pt-BR;q=0.9')=='BR','S9 q=inf/XX ignorados')
check (country_from_accept_language ('en-AA')=='','S9 AA nao e pais')
th =LoginThrottle ()
for _ in range (5 ):th .record_failure ('1.2.3.4','straße117')
check (th .is_blocked ('1.2.3.4','STRASSE117'),'S14 throttle casefold (500#17)')
c =client ('sara')
with get_db ()as conn :
    conn .execute ("UPDATE users SET is_admin=1.9 WHERE username='sara'")
d =c .get ('/auth/me').get_json ()
check (d .get ('is_admin')is False and is_user_admin ('sara')is False ,
'S15 is_admin float 1.9 payload=porta (300#160)')
# display duplicado
c1 =client ('tania');c2 =client ('ubira')
r1 =c1 .post ('/profile/name',json ={'display_name':'Gabriel GM'})
r2 =c2 .post ('/profile/name',json ={'display_name':'gabriel gm'})
check (r1 .status_code ==200 and r2 .status_code ==400 ,
f'S10 display duplicado recusado ({r1 .status_code },{r2 .status_code })')
# perfil status desconhecido fora
user ('vera')
game ('g-misterio','vera','otto',status ='misterio',winner ='white')
c =client ('vera');d =c .get ('/players/vera').get_json ()
check (d .get ('stats',{}).get ('played',0 )==0 ,f"S12 status misterio fora das stats ({d .get ('stats')})")
# follow tipo errado
c =client ('otto')
r =c .post (f'/clubs/{club_id }/follow',json ={'follow':1 })
check (r .status_code ==400 ,f'S8 follow=1 recusado ({r .status_code })')

print ()
if errors :
    print ('FALHAS:',errors );sys .exit (1 )
print ('TODOS OS TESTES DA BETA 117 PASSARAM')
