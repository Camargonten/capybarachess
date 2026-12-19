"""Beta 123 (revisao continua 15 min): helpers de liquidacao e menus.

- award_game_coins nao paga quem nao jogou a partida (reproduzido na
  Beta 122: espectadora ganhou 50 moedas de partida alheia).
- settle_pvp_ratings/settle_bermuda_rating/settle_bermuda_pvp_rating/
  settle_bot_calibration exigem partida existente com os mesmos
  jogadores da linha gravada (reproduzido: settle com game_id
  fantasma mudava rating 400->500 e Bermuda rendia delta 182).
- Acessibilidade (300#227): menus picker com role=listbox/option,
  aria-selected sincronizado e navegacao ArrowUp/Down/Home/End;
  Esc devolve o foco ao gatilho.
- core/rating: CALIB2_K morto removido e docstring alinhada (300#43
  parcial; formula hardcoded segue aberta).

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta123.db python3 tests/test_beta123_audit.py
"""
import os ,shutil ,subprocess ,sys 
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
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'shell-{SW_V}'in read ('static','sw.js')and f'?v={ASSET_V}'in tpl ,'SW/assets beta123')
check ('body.beta-focus #connection-toast'in tpl ,'regra CSS do Gabriel preservada')
for marker in ('id="auth-language-menu" class=','role="listbox"','role="option"',
'aria-selected="true"','syncPickerSelected','focusPickerOption',
"'ArrowDown'","'Home'","'End'"):
    check (marker in tpl ,f'template {marker }')
check (tpl .count ('role="option"')>=29 ,'opcoes dos 4 menus com role=option')
check ('createClubBusy = false; return alert'in tpl ,'trava criar clube libera sem nome')
check ('joinClubBusy = false; return;'in tpl ,'trava entrar clube libera ao cancelar senha')
check ('CALIB2_K'not in read ('core','rating.py'),'CALIB2_K morto removido')
check ('_game_players_match'in read ('core','rating.py'),'guarda de participantes no rating')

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
// Simula syncPickerSelected/focusPickerOption isolados.
const src=html.match(/function pickerOptions[\s\S]*?\n        \}\n        document\.addEventListener\('keydown', event => \{/)[0]
  .replace(/\n        document\.addEventListener\('keydown', event => \{$/,'');
function opt(onclick){return {attrs:{onclick},getAttribute(k){return this.attrs[k]||null},
  setAttribute(k,v){this.attrs[k]=v},focus(){global.document.activeElement=this}}}
const opts=[opt("setLanguage('pt')"),opt("setLanguage('en')"),opt("setLanguage('es')")];
const menu={querySelectorAll:()=>opts};
global.document={getElementById:id=>id==='m'?menu:null,activeElement:null};
eval(src);
syncPickerSelected('m',"setLanguage('en')");
ok(opts[1].attrs['aria-selected']==='true'&&opts[0].attrs['aria-selected']==='false',
   'aria-selected acompanha a escolha');
focusPickerOption(menu,0); ok(document.activeElement===opts[0],'foco primeira opcao');
focusPickerOption(menu,-1); ok(document.activeElement===opts[2],'foco circula p/ ultima');
focusPickerOption(menu,3); ok(document.activeElement===opts[0],'foco circula p/ primeira');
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
import blueprints .game as g 
from core .rating import (settle_pvp_ratings ,settle_bermuda_rating ,
settle_bermuda_pvp_rating )
app =install (xadrez .app );app .testing =True 
START ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
MODES =('bullet','blitz','rapid')

def client (u ):
    c =app .test_client ();c .get ('/auth/config');limiter ._requests .clear ()
    r =c .post ('/register',json ={'username':u ,'password':'Trilha!987'})
    assert r .status_code ==200 ,(u ,r .status_code ,r .get_json ())
    limiter ._requests .clear ();return c 

ana =client ('b123_ana');bia =client ('b123_bia');eve =client ('b123_eve')

def game (c ,gid ,white ,black ,gtype ='pvp'):
    c .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,status,fen,history,turn) "
    "VALUES (?,?,?,?,?,'checkmate',?,'[]','w')",
    (gid ,white ,black ,white ,gtype ,START ))

def scalar (c ,sql ,p =()):
    return c .execute (sql ,p ).fetchone ()[0 ]

with get_db ()as c :
    game (c ,'b123g1','b123_ana','Bot:1','bot')
    # 1. Nao-participante nao recebe moeda da partida alheia.
    check (g .award_game_coins (c ,'b123g1','b123_eve',50 )==0 ,'award nao-participante 0')
    check (scalar (c ,"SELECT coins FROM users WHERE username='b123_eve'")==100 ,
    'saldo da espectadora intacto')
    check (scalar (c ,"SELECT COUNT(*) FROM game_coin_awards WHERE game_id='b123g1'")==0 ,
    'sem award gravado p/ nao-participante')
    check (g .award_game_coins (c ,'b123g1','b123_ana',30 )==30 ,'participante recebe')
    check (g .award_game_coins (c ,'b123g1','b123_ana',30 )==0 ,'participante nao duplica')

    # 2. Settle fantasma / jogadores trocados nao liquida rating.
    settle_pvp_ratings (c ,'b123-fantasma','b123_ana','b123_bia','white')
    check (scalar (c ,"SELECT rating FROM users WHERE username='b123_ana'")==400 ,
    'rating intacto apos settle fantasma')
    check (scalar (c ,"SELECT COUNT(*) FROM game_rating_results WHERE game_id='b123-fantasma'")==0 ,
    'sem registro de settle fantasma')
    game (c ,'b123g2','b123_ana','b123_bia')
    settle_pvp_ratings (c ,'b123g2','b123_bia','b123_ana','white')# cores trocadas
    check (scalar (c ,"SELECT COUNT(*) FROM game_rating_results WHERE game_id='b123g2'")==0 ,
    'jogadores trocados nao liquidam')
    settle_pvp_ratings (c ,'b123g2','b123_ana','b123_bia','white')# controle
    check (scalar (c ,"SELECT COUNT(*) FROM game_rating_results WHERE game_id='b123g2'")==2 ,
    'controle: partida real liquida os dois')
    settle_pvp_ratings (c ,'b123g2','b123_ana','b123_bia','white')
    check (scalar (c ,"SELECT COUNT(*) FROM game_rating_results WHERE game_id='b123g2'")==2 ,
    'settle repetido nao duplica')

    # 3. Bermuda (bot e PvP) e calibracao 1 idem.
    check (settle_bermuda_rating (c ,'b123-fantasma2','bot','blitz',1 ,800 ,
    'Bot:1','b123_eve','black',MODES )==0 ,'bermuda fantasma delta 0')
    check (scalar (c ,"SELECT COUNT(*) FROM game_rating_results WHERE game_id='b123-fantasma2'")==0 ,
    'sem registro bermuda fantasma')
    game (c ,'b123g3','Bot:1','b123_eve','bot')
    check (settle_bermuda_rating (c ,'b123g3','bot','blitz',1 ,800 ,
    'Bot:1','b123_eve','black',MODES )!=0 ,'controle: bermuda real liquida')
    check (settle_bermuda_pvp_rating (c ,'b123-fantasma3','blitz',
    'b123_ana','b123_bia','white',MODES )==0 ,'bermuda pvp fantasma 0')
    # Beta 155 (300#44): calibracao 1 removida; sem settle fantasma.

    # 4. Auditoria paralela: data BLOB de clube, missao BLOB, desafio futuro.
from blueprints .social import _club_parse_text 
import datetime as _dt 
check (_club_parse_text (b'2026-12-13 10:00:00')==_dt .datetime (2026 ,12 ,13 ,10 ),
'ends_at BLOB de guerra decodifica (nao cancela a toa)')
check (_club_parse_text ('lixo')is None and _club_parse_text (None )is None ,
'data ilegivel segue None')
with get_db ()as c :
    c .execute ("INSERT OR IGNORE INTO missions (username,mission_id,progress,completed,claimed) "
    "VALUES ('b123_ana',CAST(2 AS BLOB),99999,1,0)")
limiter ._requests .clear ()
r =ana .get ('/missions')
_m2 =[m for m in r .get_json ().get ('missions',[])if m .get ('id')==2 ]
check (r .status_code ==200 and _m2 and _m2 [0 ].get ('completed')in (1 ,True )
and _m2 [0 ].get ('progress',0 )>0 ,f'missao BLOB aparece concluida no payload ({_m2 })')
with get_db ()as c :
    c .execute ("UPDATE users SET google_sub='g-ana' WHERE username='b123_ana'")
    c .execute ("UPDATE users SET google_sub='g-bia' WHERE username='b123_bia'")
    cur =c .execute ("INSERT INTO clubs (name,leader) VALUES ('Clube B123','b123_ana')")
    club_id =cur .lastrowid 
    c .execute ("INSERT INTO club_members (club_id,username,role) VALUES (?,'b123_ana','leader')",(club_id ,))
    c .execute ("INSERT INTO club_members (club_id,username,role) VALUES (?,'b123_bia','member')",(club_id ,))
    cur =c .execute ("INSERT INTO club_challenges (club_id,creator,time_control,mode,status,created_at) "
    "VALUES (?,'b123_ana','180,2','blitz','open',datetime('now','+10 years'))",(club_id ,))
    future_ch =cur .lastrowid 
    cur =c .execute ("INSERT INTO club_challenges (club_id,creator,time_control,mode,status) "
    "VALUES (?,'b123_bia','180,2','blitz','open')",(club_id ,))
    legit_ch =cur .lastrowid 
limiter ._requests .clear ()
r =bia .post (f'/clubs/{club_id }/accept_challenge',json ={'challenge_id':future_ch })
check (r .status_code ==400 ,f'desafio futuro nao e aceitavel ({r .status_code })')
with get_db ()as c :
    check (scalar (c ,"SELECT status FROM club_challenges WHERE id=?",(future_ch ,))=='expired',
    'desafio futuro expira na varredura')
    check (scalar (c ,"SELECT status FROM club_challenges WHERE id=?",(legit_ch ,))=='open',
    'desafio legitimo segue aberto')

    # 5. HTTP segue vivo: health + home com menus acessiveis.
limiter ._requests .clear ()
r =ana .get ('/health')
check (r .status_code ==200 and f'{APP_VERSION}'in r .get_data (as_text =True ),'health beta123')
r =ana .get ('/')
check (r .status_code ==200 and 'syncPickerSelected'in r .get_data (as_text =True ),
'home 200 com menus role/setas')

print ('ERROS:',errors if errors else 'nenhum')
sys .exit (1 if errors else 0 )
