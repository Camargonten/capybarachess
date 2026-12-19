"""Beta 122 (revisao continua 15 min): fila da Beta 121.

- Conta Google nova ganha a marca welcome_coins (trava anti-farm de
  24 h das moedas iniciais, igual ao cadastro com senha).
- Helpers genericos: award_game_coins/claim_result_settlement de
  partida inexistente nao pagam nem consomem claim; amount
  nao-int/bool/gigante falha fechado sem crash.
- Acessibilidade (300#227/#274): aria-expanded sincronizado nos
  menus de idioma/cor/ritmo e no botao Mais, aria-controls nos
  gatilhos, Esc fecha menu picker aberto.

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta122.db python3 tests/test_beta122_audit.py
"""
import os ,shutil ,subprocess ,sys ,time 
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
check (f'shell-{SW_V}'in read ('static','sw.js')and f'?v={ASSET_V}'in tpl ,'SW/assets beta122')
check ('body.beta-focus #connection-toast'in tpl ,'regra CSS do Gabriel preservada')
# Beta 137 (300#153): marca via helper unico mark_new_account_welcome
check ('mark_new_account_welcome(conn, username'in read ('xadrez.py')
and 'welcome_coins:'in read ('core','constants.py'),
'Google novo grava welcome_coins')
for marker in ('syncMenuExpanded','closePickerMenus',
'aria-controls="auth-language-menu"','aria-controls="lobby-language-menu"',
'aria-controls="color-menu"','aria-controls="time-menu"',
'aria-controls="notifications-panel"'):
    check (marker in tpl ,f'template {marker }')
beta_js =read ('static','capybara-beta.js')
check ('syncMoreExpanded'in beta_js and 'aria-expanded="false" aria-controls="beta-more-card"'in beta_js ,
'botao Mais aria-expanded/controls')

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
// Simula o helper isolado: expanded segue a classe hidden.
const src=html.match(/function syncMenuExpanded[\s\S]*?\n        \}/)[0];
const els={'t':{attrs:{},setAttribute(k,v){this.attrs[k]=v}},
           'm':{classList:{contains:c=>c==='hidden'&&els.m._hidden},_hidden:true}};
global.document={getElementById:id=>els[id]||null};
eval(src);
syncMenuExpanded('t','m'); ok(els.t.attrs['aria-expanded']==='false','menu fechado expanded=false');
els.m._hidden=false; syncMenuExpanded('t','m');
ok(els.t.attrs['aria-expanded']==='true','menu aberto expanded=true');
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
app =install (xadrez .app );app .testing =True 
START ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'

def client (u ):
    c =app .test_client ();c .get ('/auth/config');limiter ._requests .clear ()
    r =c .post ('/register',json ={'username':u ,'password':'Trilha!987'})
    assert r .status_code ==200 ,(u ,r .status_code ,r .get_json ())
    limiter ._requests .clear ();return c 
def one (sql ,p =()):
    with get_db ()as c :
        r =c .execute (sql ,p ).fetchall ()
    return r [0 ]if r else None 

ana =client ('b122_ana')
check (one ("SELECT value FROM server_state WHERE key='welcome_coins:b122_ana'")is not None ,
'cadastro senha mantem marca welcome_coins')

# 1. Partida fantasma nao paga nem consome claim.
with get_db ()as c :
    check (g .award_game_coins (c ,'nao-existe','b122_ana',50 )==0 ,'award fantasma 0')
    check (g .claim_result_settlement (c ,'pvp_rating','nao-existe')is False ,'claim fantasma False')
    check (c .execute ("SELECT coins FROM users WHERE username='b122_ana'").fetchone ()[0 ]==100 ,
    'saldo intacto apos fantasma')
    check (c .execute ("SELECT COUNT(*) FROM game_coin_awards WHERE game_id='nao-existe'").fetchone ()[0 ]==0 ,
    'sem award fantasma gravado')
    check (c .execute ("SELECT COUNT(*) FROM game_result_settlements WHERE game_id='nao-existe'").fetchone ()[0 ]==0 ,
    'sem claim fantasma gravado')

    # 2. Amount corrompido nao crasha nem paga (partida real).
with get_db ()as c :
    c .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,status,fen,history,turn) "
    "VALUES ('b122real','b122_ana','Bot:1','b122_ana','bot','checkmate',?,'[]','w')",(START ,))
    for bad in ('50',50.5 ,True ,None ,-5 ,0 ,10 **9 ):
        check (g .award_game_coins (c ,'b122real','b122_ana',bad )==0 ,f'amount {bad !r } recusado')
    check (g .award_game_coins (c ,'b122real','b122_ana',30 )==30 ,'amount valido paga 1x')
    check (g .award_game_coins (c ,'b122real','b122_ana',30 )==0 ,'award repetido nao duplica')
    check (g .claim_result_settlement (c ,'pvp_rating','b122real')is True ,'claim partida real consome')
    check (g .claim_result_settlement (c ,'pvp_rating','b122real')is False ,'claim repetido recusado')
    # Missoes do bot sem partida: claim central barra (rollback).
    check (g .update_bot_missions_for_result (c ,'bot','b122_ana','Bot:1',500 ,180 ,2 ,
    'white','checkmate',[],game_id ='fantasma-missoes')==[],'missoes fantasma []')

    # 3. HTTP segue vivo: health + home.
limiter ._requests .clear ()
r =ana .get ('/health')
check (r .status_code ==200 and f'{APP_VERSION}'in r .get_data (as_text =True ),'health beta122')
r =ana .get ('/')
check (r .status_code ==200 and 'syncMenuExpanded'in r .get_data (as_text =True ),'home 200 com menus aria')

print ('ERROS:',errors if errors else 'nenhum')
sys .exit (1 if errors else 0 )
