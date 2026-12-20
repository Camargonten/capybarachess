"""Beta 119 (revisao continua 15 min): fila da Beta 118 + auditoria.

- Gambitos: idea de variants/exercises e nomes de variantes nos
  7 idiomas (100 ideias unicas x 5 novos, propagadas aos 500
  exercicios); totais de Estudos derivados dos dados (300#286);
  troca de selecao no tabuleiro de gambito; checkpoint do relogio
  sem gravar o estado inteiro a cada 5 s (300#285 parcial);
  trocar idioma nao reinicia puzzle/exercicio em andamento.
- Jogo: username em BLOB liquida rating PvP e aparece no
  describe_ratings; semente Bermuda e exibicao humana clampadas;
  cache de analise com game_id em BLOB normalizado (sem recalcular
  Stockfish para sempre); takeback com teto fisico de relogio;
  claim_timeout repara last_move_time futuro; replay com id em
  BLOB nao e 500.
- Social: JPEG APPn entre scans sem GPS, missao/voto/presenca/
  bot classico em BLOB sem duplicar, desafio/chat BLOB expirando,
  Accept-Language com q em qualquer posicao.
- i18n residual: aria Reproduzir/Pausar, titulo do selo e folha
  Mais acompanham o idioma.

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta119.db python3 tests/test_beta119_audit.py
"""
import hashlib ,json ,os ,shutil ,subprocess ,sys ,time 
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
tpl =__import__ ('i18n_fonte').com_dicionarios (tpl )# Beta 293 (item 6)
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'shell-{SW_V}'in read ('static','sw.js')and f'?v={ASSET_V}'in tpl ,'SW/assets beta119')
check ('body.beta-focus #connection-toast'in tpl ,'regra CSS do Gabriel preservada')
for marker in ('loadI18nLanguage',"localizeStaticPhrase('Reproduzir')",
"localizeStaticPhrase('Pausar')",'localizeSealDescription(sealDescriptions[userData.seal])'):
    check (marker in tpl ,f'frontend {marker }')
studies =read ('static','capybara-studies.js')
for marker in ('function exerciseTotal','function gambitExerciseTotal',
'function variantName','function exerciseVariantName',
'pauseTimer(true)','lastTimerText','targetPiece && targetPiece.color === gambitGame.turn()',
'studyStep > 0'):
    check (marker in studies ,f'studies {marker }')
check ("'/500'"not in studies and "'/50"not in studies and '% 50'not in studies ,
'studies sem totais 50/500 fixos (300#286)')
check ("moreCard.setAttribute('aria-label', L('Mais opções'))"in read ('static','capybara-beta.js'),
'folha Mais acompanha idioma')

# Gambitos: idea/nomes nos 7 idiomas em variants e exercises.
raw =read ('static','capybara-gambits.js')
gambits =json .loads (raw [raw .index ('['):].rstrip ().rstrip (';'))
LANGS ={'pt','en','es','fr','ru','de','hi'}
check (len (gambits )==10 ,'10 gambitos')
for g in gambits :
    check (len (g ['variants'])==10 and len (g ['exercises'])==50 ,f"estrutura {g ['id']}")
    for v in g ['variants']:
        check (set (v ['idea'])==LANGS and all (v ['idea'][l ].strip ()for l in LANGS ),
        f"variant idea 7 idiomas {g ['id']}/{v ['name']}")
        check (set (v ['names'])==LANGS and all (v ['names'][l ].strip ()for l in LANGS ),
        f"variant names 7 idiomas {g ['id']}/{v ['name']}")
    for e in g ['exercises']:
        check (set (e ['idea'])==LANGS and all (e ['idea'][l ].strip ()for l in LANGS ),
        f"exercise idea 7 idiomas {e ['id']}")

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
const counts=['en','es','fr','ru','de','hi'].map(l=>{const sb={window:{}};require('vm').runInNewContext(require('fs').readFileSync('static/i18n/'+l+'.js','utf8'),sb);return Object.keys(sb.window.__capybaraI18n[l].feature).length;});
ok(counts.every(c=>c===1142),'feature 1142 chaves nos 6 idiomas (Beta 345: +6 redesign; Beta 298: desafio/link)');
// dados dos gambitos carregam e ideias nao caem mais para EN
global.window={}; require('./static/capybara-gambits.js');
const G=window.CAPYBARA_GAMBITS;
ok(G.every(g=>g.variants.every(v=>v.idea.es&&v.idea.hi&&v.names.ru)),'gambitos es/hi/ru presentes');
ok(G[0].variants[0].idea.es!==G[0].variants[0].idea.en,'idea es nao e copia do en');
process.exit(fails?1:0);
"""
    proc =subprocess .run ([node ,'-e',script ],cwd =ROOT ,capture_output =True ,text =True ,timeout =120 )
    print (proc .stdout ,end ='')
    if proc .stderr :print (proc .stderr ,end ='')
    check (proc .returncode ==0 ,'prova Node frontend')

import xadrez 
from _csrf_client import install 
from core .db import get_db 
from core .security import limiter 
from core .rating import settle_pvp_ratings ,describe_ratings ,ensure_bermuda_profiles 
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
def game (gid ,w ,b ,status ='active',gtype ='pvp',turn ='w',ti =180 ,tinc =2 ,
wt =180 ,bt =180 ,last =None ,classic ='',fen =None ,history ='[]'):
    with get_db ()as c :
        c .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,status,fen,history,turn,time_initial,time_increment,white_time,black_time,last_move_time,classic_mode) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (gid ,w ,b ,w ,gtype ,status ,fen or START ,history ,turn ,ti ,tinc ,
        wt ,bt ,time .time ()if last is None else last ,classic ))
def one (sql ,p =()):
    with get_db ()as c :
        r =c .execute (sql ,p ).fetchall ()
    return r [0 ]if r else None 

alice =client ('b119_alice');bob =client ('b119_bob');carol =client ('b119_carol')

# Username em BLOB: rating PvP liquida (antes: 400/400 e zero registros).
with get_db ()as c :
    c .execute ("UPDATE users SET username=CAST('b119_alice' AS BLOB) WHERE username='b119_alice'")
with get_db ()as c :
    c .execute ("INSERT OR IGNORE INTO games (id,white_user,black_user,creator_user) "
    "VALUES (?,?,?,?)",('b119g1','b119_alice','b119_bob','b119_alice'))# Beta 123: settle exige partida real
    settle_pvp_ratings (c ,'b119g1','b119_alice','b119_bob','white')
row =one ("SELECT rating FROM users WHERE CAST(username AS TEXT)='b119_alice'")
check (row and row ['rating']==500 ,f"username BLOB liquida rating ({row ['rating']if row else None })")
row =one ("SELECT count(*) AS n FROM game_rating_results WHERE game_id='b119g1'")
check (row and row ['n']==2 ,'dois registros de liquidacao')
with get_db ()as c :
    desc =describe_ratings (c ,'pvp','',0 ,0 ,'b119_alice','b119_bob','b119_alice')
check (desc .get ('my_rating')==500 and desc .get ('opp_rating')==300 ,
f"describe_ratings com username BLOB ({desc })")
# Idempotencia: liquidar de novo nao muda nada.
with get_db ()as c :
    settle_pvp_ratings (c ,'b119g1','b119_alice','b119_bob','white')
row =one ("SELECT rating FROM users WHERE CAST(username AS TEXT)='b119_alice'")
check (row and row ['rating']==500 ,'liquidacao idempotente')

# Semente Bermuda clampada + exibicao humana clampada.
with get_db ()as c :
    c .execute ("UPDATE users SET rating=999999999, calibrated=1 WHERE username='b119_carol'")
    ensure_bermuda_profiles (c ,'b119_carol',('bullet','blitz','rapid'))
row =one ("SELECT max(rating) AS m FROM classic_profiles WHERE username='b119_carol'")
check (row and row ['m']==10000 ,f"semente Bermuda clampada ({row ['m']if row else None })")
with get_db ()as c :
    desc =describe_ratings (c ,'pvp','',0 ,0 ,'b119_carol','b119_bob','b119_carol')
check (desc .get ('my_rating')==10000 ,f"exibicao humana clampada ({desc .get ('my_rating')})")

# Replay com id em BLOB: 200, nao 500.
with get_db ()as c :
    c .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,status,fen,history,turn) "
    "VALUES (CAST('b119replay' AS BLOB),'b119_bob','b119_carol','b119_bob','pvp','resigned',?,'[]','w')",(START ,))
r =bob .get ('/game/b119replay/replay');d =r .get_json ()or {}
check (r .status_code ==200 and (d .get ('game')or {}).get ('id')=='b119replay',
f"replay id BLOB ({r .status_code })")

# claim_timeout repara last_move_time futuro; depois liquida normal.
game ('b119future','b119_bob','b119_carol',wt =1 ,last =time .time ()+365 *86400 )
r =bob .post ('/game/b119future/claim_timeout',json ={})
row =one ("SELECT last_move_time, status FROM games WHERE id='b119future'")
check (r .status_code ==200 and row and abs (row ['last_move_time']-time .time ())<60 
and row ['status']=='active','claim_timeout repara futuro sem liquidar na hora')
with get_db ()as c :
    c .execute ("UPDATE games SET last_move_time=? WHERE id='b119future'",(time .time ()-10 ,))
r =bob .post ('/game/b119future/claim_timeout',json ={});d =r .get_json ()or {}
row =one ("SELECT status, winner FROM games WHERE id='b119future'")
check (d .get ('success')and row and row ['status']=='timeout'and row ['winner']=='black',
f"claim_timeout liquida apos reparo ({d })")

# Cache de analise com game_id em BLOB: normaliza e reaproveita.
hist =json .dumps ([{'uci':'e2e4','san':'e4'}])
game ('b119an','b119_bob','b119_carol',status ='resigned',turn ='b',history =hist )
with get_db ()as c :
    c .execute ("INSERT INTO game_analysis (game_id,history_len,payload) VALUES (CAST('b119an' AS BLOB),1,?)",
    (json .dumps ({'history_hash':'velho'}),))
import core .analysis as ca 
from core .analysis import PRECISION_VERSION ,analysis_cache_versions 
calls =[0 ]
orig =ca .analyze_game 
def fake_analyze (moves ,**kwargs ):# Beta 225: aceita is_cancelled do endpoint
    calls [0 ]+=1 
    return {'precision_version':PRECISION_VERSION ,
    **analysis_cache_versions (),# Beta 137: engine/book atuais
    'history_hash':hashlib .sha256 ('\n'.join (moves ).encode ()).hexdigest (),
    'moves':[{'category':'bom','accuracy':90 ,'win_before':50 ,'win_after':55 }],
    'positions':[{'win_white':50 ,'cp':0 ,'mate':None },{'win_white':55 ,'cp':10 ,'mate':None }],
    'accuracy':{'white':90 ,'black':None },'counts':{'white':{'bom':1 },'black':{}},'categories':{}}# Beta 129: forma real
ca .analyze_game =fake_analyze 
try :
    r1 =bob .post ('/game/b119an/analysis',json ={})
    r2 =bob .post ('/game/b119an/analysis',json ={})
finally :
    ca .analyze_game =orig 
check (calls [0 ]==1 ,f"analise calculada uma vez ({calls [0 ]})")
check ((r2 .get_json ()or {}).get ('cached')is True ,'segunda analise vem do cache')
row =one ("SELECT count(*) AS n FROM game_analysis WHERE CAST(game_id AS TEXT)='b119an'")
check (row and row ['n']==1 ,'linha BLOB normalizada (uma so)')

# Takeback: historico com relogio gigante nao ressuscita 24h num 180+2.
fen4 ='rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2'
hist4 =json .dumps ([
{'uci':'e2e4','san':'e4','white_time':86400 ,'black_time':86400 },
{'uci':'e7e5','san':'e5','white_time':86400 ,'black_time':86400 }])
game ('b119tb','b119_bob','b119_carol',gtype ='bot',fen =fen4 ,history =hist4 )
# bot nas pretas: takeback de treino volta os dois lances
with get_db ()as c :
    c .execute ("UPDATE games SET black_user='CapivaraBot1' WHERE id='b119tb'")
r =bob .post ('/game/b119tb/takeback',json ={'action':'request'});d =r .get_json ()or {}
check (r .status_code ==200 and d .get ('white_time',99999 )<=184 and d .get ('black_time',99999 )<=184 ,
f"takeback teto fisico ({r .status_code } {d .get ('white_time')}/{d .get ('black_time')})")
# Relogio legitimo com incremento acumulado preservado.
check (g ._clocks_after_history (hist4 ,180 ,180 ,180 ,2 )==(182.0 ,182.0 ),'_clocks_after_history teto 180+2x1 lance')
legit =json .dumps ([{'uci':'e2e4','white_time':181.5 ,'black_time':179.0 }])
check (g ._clocks_after_history (legit ,180 ,180 ,180 ,2 )==(181.5 ,179.0 ),
'_clocks_after_history preserva legitimo')
check (g ._clocks_after_history (hist4 ,0 ,0 ,0 ,0 )==(86400.0 ,86400.0 ),
'_clocks_after_history sem relogio sem teto inventado')

# --- Social/user: BLOB nao duplica nem vaza ---
from blueprints .user import _strip_jpeg_exif ,ensure_classic_profile 
from core .security import country_from_accept_language 
def _seg (m ,payload ):return b'\xff'+bytes ([m ])+(len (payload )+2 ).to_bytes (2 ,'big')+payload 
_sof =_seg (0xC0 ,bytes ([8 ,0 ,1 ,0 ,1 ,1 ,1 ,0x11 ,0 ]))
_sos =_seg (0xDA ,bytes ([1 ,1 ,0 ,0 ,63 ,0 ]))
_app1 =_seg (0xE1 ,b'Exif\x00\x00GPS-SECRET')
_jpeg =b'\xff\xd8'+_sof +_sos +b'\x00\x11'+_app1 +_sos +b'\x22\x33\xff\xd9'
check (b'GPS-SECRET'not in _strip_jpeg_exif (_jpeg ),'JPEG APP1 entre scans removido (GPS)')
check (country_from_accept_language ('en-US;level=1;q=0.1, pt-BR;q=0.9')=='BR',
'Accept-Language q apos outro parametro')
check (country_from_accept_language ('pt-BR;q=0.9;foo=bar, en-US;q=0.1')=='BR',
'Accept-Language q antes de outro parametro')

# Missao em BLOB: GET nao duplica e claim paga uma vez.
from core .constants import MISSION_DEFINITIONS 
_mid ,_target ,_reward =MISSION_DEFINITIONS [0 ][0 ],MISSION_DEFINITIONS [0 ][2 ],MISSION_DEFINITIONS [0 ][3 ]
with get_db ()as c :
    c .execute ("DELETE FROM missions WHERE CAST(username AS TEXT)='b119_carol'")
    c .execute ("INSERT INTO missions(username,mission_id,progress,completed,claimed) "
    "VALUES(CAST('b119_carol' AS BLOB),?,?,1,0)",(_mid ,_target ))
    _coins0 =c .execute ("SELECT coins FROM users WHERE username='b119_carol'").fetchone ()[0 ]
r =carol .get ('/missions')
row =one ("SELECT count(*) AS n FROM missions WHERE CAST(username AS TEXT)='b119_carol' AND mission_id=?",(_mid ,))
check (r .status_code ==200 and row ['n']==1 ,f"missao BLOB nao duplica no GET ({row ['n']})")
limiter ._requests .clear ()
r =carol .post ('/missions/claim',json ={'mission_id':_mid });d =r .get_json ()or {}
row =one ("SELECT coins FROM users WHERE username='b119_carol'")
check (r .status_code ==200 and row ['coins']==_coins0 +_reward ,
f"claim missao BLOB paga uma vez ({r .status_code } {_coins0 }->{row ['coins']})")
limiter ._requests .clear ()
r =carol .post ('/missions/claim',json ={'mission_id':_mid })
check (r .status_code in (400 ,409 ),'claim repetido nao paga de novo')

# Desafio direto com created_at em BLOB expira (nao bloqueia para sempre).
with get_db ()as c :
    c .execute ("INSERT INTO user_presence(username,last_seen_at) VALUES('b119_bob',CURRENT_TIMESTAMP) "
    "ON CONFLICT(username) DO UPDATE SET last_seen_at=CURRENT_TIMESTAMP")
    cur =c .execute ("INSERT INTO direct_challenges(sender,recipient,time_control,status,created_at) "
    "VALUES('b119_alice','b119_bob','180,2','pending',CAST('2000-01-01 00:00:00' AS BLOB))")
    _chid =cur .lastrowid 
limiter ._requests .clear ()
r =bob .get ('/challenges/direct');d =r .get_json ()or {}
check (not d .get ('incoming'),'desafio BLOB antigo nao aparece')
limiter ._requests .clear ()
r =bob .post ('/challenges/direct/respond',json ={'challenge_id':_chid ,'accept':False })
check (r .status_code ==404 ,'desafio BLOB antigo nao responde')

# Bots classicos: bot em BLOB nao duplica.
with get_db ()as c :
    c .execute ("DELETE FROM classic_bots WHERE CAST(username AS TEXT)='b119_carol'")
    c .execute ("INSERT INTO classic_bots(username,bot_number,mode,name_pt,name_en,name_es,name_fr,rating,style) "
    "VALUES(CAST('b119_carol' AS BLOB),1,'blitz','X','X','X','X',2850,'solid')")
ensure_classic_profile ('b119_carol')
row =one ("SELECT count(*) AS n FROM classic_bots WHERE CAST(username AS TEXT)='b119_carol' "
"AND CAST(mode AS TEXT)='blitz' AND bot_number=1")
check (row ['n']==1 ,f"bot classico BLOB nao duplica ({row ['n']})")

# Voto de enquete em BLOB nao conta duas vezes.
with get_db ()as c :
    cur =c .execute ("INSERT INTO clubs (name, leader, privacy) VALUES ('Clube B119','b119_alice','public')")
    _club =cur .lastrowid 
    c .execute ("INSERT INTO club_members (club_id, username, role) VALUES (?, 'b119_alice', 'leader')",(_club ,))
    cur =c .execute ("INSERT INTO club_polls (club_id, question, options, created_by, status) "
    "VALUES (?, 'Q?', '[\"A\",\"B\"]', 'b119_alice', 'open')",(_club ,))
    _poll =cur .lastrowid 
    c .execute ("INSERT INTO club_poll_votes (poll_id, username, option_index) VALUES (?, CAST('b119_alice' AS BLOB), 0)",(_poll ,))
limiter ._requests .clear ()
r =alice .post (f'/clubs/{_club }/polls/{_poll }/vote',json ={'option_index':1 })
row =one ("SELECT count(*) AS n FROM club_poll_votes WHERE poll_id=?",(_poll ,))
check (r .status_code ==200 and row ['n']==1 ,f"voto BLOB nao duplica ({row ['n']})")
r =alice .get (f'/clubs/{_club }');d =r .get_json ()or {}
_polls =((d .get ('extra')or {}).get ('polls')or [])
check (_polls and _polls [0 ].get ('votes')==[0 ,1 ],f"voto contado uma vez ({_polls })")

# Presenca em BLOB: ping normaliza e ranking nao duplica.
with get_db ()as c :
    c .execute ("DELETE FROM user_presence WHERE CAST(username AS TEXT)='b119_bob'")
    c .execute ("INSERT INTO user_presence(username,last_seen_at) VALUES(CAST('b119_bob' AS BLOB),CURRENT_TIMESTAMP)")
limiter ._requests .clear ()
r =bob .post ('/presence/ping',json ={})
row =one ("SELECT count(*) AS n FROM user_presence WHERE CAST(username AS TEXT)='b119_bob'")
check (r .status_code ==200 and row ['n']==1 ,f"presenca BLOB normalizada ({row ['n']})")
r =alice .get ('/ranking/online');d =r .get_json ()or {}
_names =[x ['username']for x in d .get ('ranking',[])]
check (_names .count ('b119_bob')==1 ,'ranking sem duplicar presenca BLOB')

# Limpeza apaga chat antigo mesmo com created_at em BLOB.
import core .db as dbmod 
with get_db ()as c :
    c .execute ("INSERT INTO game_chat(game_id,sender,message,created_at) "
    "VALUES('b119chat','b119_alice','old-blob',CAST(datetime('now','-30 days') AS BLOB))")
dbmod ._last_chat_purge =0 
with get_db ()as c :
    dbmod .cleanup_ephemeral_sessions (c ,'b119_alice')
row =one ("SELECT count(*) AS n FROM game_chat WHERE game_id='b119chat'")
check (row ['n']==0 ,'cleanup apaga chat BLOB antigo')


print ()
if errors :
    print (f'{len (errors )} FALHA(S)');sys .exit (1 )
print ('Beta 119: todas as verificacoes passaram.')
