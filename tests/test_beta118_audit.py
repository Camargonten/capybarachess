"""Beta 118 (revisão contínua 15 min): fila da Beta 117.

- notes dos gambitos nos 5 idiomas restantes (es/fr/ru/de/hi);
- toggles de settings em fila serial (sem corrida de sequência);
- textos dinâmicos (classicModeName, formatEloRange, brasões) nos
  7 idiomas;
- relógios com teto (86400 s) e last_move_time futuro reparado;
- contribuição de visitante não vaza war_points (500#305);
- CSV de membros com teto (500#302) e payload do clube com clamp
  (500#309);
- rematch clássico amarrado à partida (sem rerrolar).

Rode contra banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta118.db python3 tests/test_beta118_audit.py
"""
import json ,os ,shutil ,subprocess ,sys ,time 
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
check (f'shell-{SW_V}'in read ('static','sw.js')and f'?v={ASSET_V}'in tpl ,'SW/assets beta118')
check ('body.beta-focus #connection-toast'in tpl ,'regra CSS do Gabriel preservada')
for marker in ('function classicModeName','classicModeName(classicMode)',
'classicModeName(displayRatings.mode)','classicModeName(summary.mode)',
'function postProfileSettings','profileSettingsQueue',
"localizeStaticPhrase(b.name)",'loadI18nLanguage'):
    check (marker in tpl ,f'frontend {marker }')
check ('classicModeNames'not in tpl ,'classicModeNames fixo removido')
check (tpl .count ("fetch('/profile/settings'")==1 ,
'settings: um unico fetch, dentro da fila serial')
for phrase in ("'Rápida'","'Qualquer Elo para baixo'","'Capivara Dourada'",
"'Leão Imperial'","'{low} até {high}'"):
    check (phrase in tpl ,f'frase beta118 {phrase }')

    # Gambitos: notes nos 7 idiomas, mesmo tamanho do PT.
gambits_raw =read ('static','capybara-gambits.js')
gambits =json .loads (gambits_raw [gambits_raw .index ('['):].rstrip ().rstrip (';'))
check (len (gambits )==10 ,'10 gambitos')
for g in gambits :
    langs =set (g ['notes'].keys ())
    check (langs =={'pt','en','es','fr','ru','de','hi'},
    f"notes 7 idiomas {g ['id']}")
    check (all (len (g ['notes'][l ])==len (g ['notes']['pt'])and 
    all (isinstance (n ,str )and n .strip ()for n in g ['notes'][l ])
    for l in langs ),f"notes completas {g ['id']}")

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
// fila serial de settings: ordem dos cliques preservada mesmo com
// respostas fora de ordem (primeiro POST demora mais).
const start=html.indexOf('let profileSettingsQueue');
const end=html.indexOf('function toggleSealPref');
const sent=[];
globalThis.fetch=(url,opts)=>{const body=JSON.parse(opts.body);sent.push(body);
  const delay=body.confirm_moves===true?30:0;
  return new Promise(r=>setTimeout(()=>r({ok:true}),delay));};
eval(html.slice(start,end)+';globalThis.__post=postProfileSettings;');
(async()=>{
  const a=globalThis.__post({confirm_moves:true});
  const b=globalThis.__post({confirm_moves:false});
  await Promise.all([a,b]);
  ok(sent.length===2 && sent[0].confirm_moves===true && sent[1].confirm_moves===false,
     'settings enviados na ordem dos cliques');
  // traducoes beta118 presentes nos 6 idiomas alem do PT
  const counts=['en','es','fr','ru','de','hi'].map(l=>{const sb={window:{}};require('vm').runInNewContext(require('fs').readFileSync('static/i18n/'+l+'.js','utf8'),sb);return Object.keys(sb.window.__capybaraI18n[l].feature).length;});
  ok(counts.every(c=>c===1142),'feature 1142 chaves nos 6 idiomas (Beta 345: +6 redesign; Beta 298: desafio/link)');
  process.exit(fails?1:0);
})();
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
wt =180 ,bt =180 ,last =None ,classic =''):
    with get_db ()as c :
        c .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,status,fen,history,turn,time_initial,time_increment,white_time,black_time,last_move_time,classic_mode) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (gid ,w ,b ,w ,gtype ,status ,START ,'[]',turn ,ti ,tinc ,
        wt ,bt ,time .time ()if last is None else last ,classic ))
def one (sql ,p =()):
    with get_db ()as c :
        r =c .execute (sql ,p ).fetchall ()
    return r [0 ]if r else None 

alice =client ('b118_alice');bob =client ('b118_bob')

# Relogio com teto: white_time corrompido gigante nao vai ao payload.
game ('b118clock','b118_alice','b118_bob',wt =10 **9 ,bt =-50 )
r =alice .get ('/game/b118clock/state');d =r .get_json ()or {}
check (r .status_code ==200 and d .get ('white_time',1000000000 )<=86400 ,
f"relogio com teto no /state ({d .get ('white_time')})")
check (d .get ('black_time')==0 ,'relogio negativo com piso 0')
check (g ._capped_clock (10 **9 ,180 )==86400 and g ._capped_clock ('abc',180 )==180 
and g ._capped_clock (b'999999',180 )==86400 and g ._capped_clock (-1 ,180 )==-0.5 ,# Beta 129: piso da graca
'_capped_clock borda/BLOB')

# last_move_time futuro: reparado no poll, relogio volta a contar.
future =time .time ()+365 *86400 
game ('b118future','b118_alice','b118_bob',last =future )
r =alice .get ('/game/b118future/state');d =r .get_json ()or {}
row =one ("SELECT last_move_time FROM games WHERE id='b118future'")
check (r .status_code ==200 and row and abs (row ['last_move_time']-time .time ())<60 ,
'last_move_time futuro reparado para agora')
check (d .get ('status')=='active','partida segue ativa apos reparo')
# futuro pequeno (ruido de relogio) nao e reparado
game ('b118skew','b118_alice','b118_bob',last =time .time ()+2 )
alice .get ('/game/b118skew/state')
row =one ("SELECT last_move_time FROM games WHERE id='b118skew'")
check (row and row ['last_move_time']>time .time (),'skew de 2s preservado')

# Contribuicao: visitante nao ve war_points; membro ve.
with get_db ()as c :
    cur =c .execute ("INSERT INTO clubs (name, leader, privacy, xp, trophies, treasury, max_members) VALUES ('Clube B118','b118_alice','public',-5,-3,-9,1000000000)")
    club_id =cur .lastrowid 
    c .execute ("INSERT INTO club_members (club_id, username, role, checkins, donated) VALUES (?,?, 'leader', 3, 200)",
    (club_id ,'b118_alice'))
    cur =c .execute ("INSERT INTO club_wars (club_a, club_b, status, created_by) VALUES (?, ?, 'finished', 'b118_alice')",
    (club_id ,club_id ))
    war_id =cur .lastrowid 
    c .execute ("INSERT INTO club_war_members (war_id, club_id, username) VALUES (?,?, 'b118_alice')",
    (war_id ,club_id ))
    c .execute ("INSERT INTO club_war_games (war_id, game_id, white_user, black_user, winner) VALUES (?, 'wg1', 'b118_alice', 'b118_bob', 'white')",
    (war_id ,))
r =bob .get (f'/clubs/{club_id }');d =r .get_json ()or {}
members =(d .get ('extra')or d ).get ('members_stats')or d .get ('members_stats')or []
if not members :# payload pode vir aninhado em outra chave
    members =((d .get ('club')or {}).get ('extra')or {}).get ('members_stats')or []
check (r .status_code ==200 and bool (members ),f'detalhe do clube p/ visitante ({r .status_code })')
if members :
    m =members [0 ]
    check (m .get ('contribution')==0 ,f"visitante sem contribuicao ({m .get ('contribution')})")
    check (m .get ('checkins')==0 and m .get ('donated')==0 ,'visitante checkins/donated zerados')
extra =(d .get ('extra')or (d .get ('club')or {}).get ('extra')or d )
check (extra .get ('xp',-1 )>=0 and extra .get ('trophies',-1 )>=0 
and extra .get ('max_members',1000000000 )<=100000 ,
'payload do clube com clamp (500#309)')
r =alice .get (f'/clubs/{club_id }');d =r .get_json ()or {}
members =(d .get ('extra')or d ).get ('members_stats')or []
if not members :
    members =((d .get ('club')or {}).get ('extra')or {}).get ('members_stats')or []
if members :
    check (members [0 ].get ('contribution',0 )>=1 ,
    f"membro ve contribuicao ({members [0 ].get ('contribution')})")
check ('CLUB_EXPORT_ROWS_MAX = 5000'in read ('blueprints','social.py'),'CSV com teto 5000 (500#302, Beta 179 constante)')

# Rematch classico: sem login 401, sem game_id 400, decisao presa.
anon =app .test_client ();anon .get ('/auth/config');limiter ._requests .clear ()
r =anon .post ('/classic/rematch',json ={'game_id':'x'})
check (r .status_code ==401 ,'rematch sem login 401')
r =alice .post ('/classic/rematch',json ={'mode':'blitz'})
check (r .status_code ==400 ,'rematch sem game_id 400')
game ('b118rematch','b118_alice','b118_bob',status ='resigned',classic ='blitz')
limiter ._requests .clear ()
answers =set ()
for _ in range (5 ):
    r =alice .post ('/classic/rematch',json ={'game_id':'b118rematch'})
    answers .add ((r .get_json ()or {}).get ('accepted'))
check (len (answers )==1 ,f'rematch nao rerrola ({answers })')
r =bob .post ('/classic/rematch',json ={'game_id':'b118clock'})
check (r .status_code in (400 ,404 ),'rematch de partida ativa/sem classic recusado')
game ('b118rematch2','b118_alice','b118_bob',status ='active',classic ='blitz')
r =alice .post ('/classic/rematch',json ={'game_id':'b118rematch2'})
check (r .status_code ==400 ,'rematch de partida ativa recusado')

print ()
if errors :
    print (f'{len (errors )} FALHA(S)');sys .exit (1 )
print ('Beta 118: todas as verificacoes passaram.')
