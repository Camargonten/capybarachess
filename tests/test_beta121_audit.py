"""Beta 121 (revisao continua 15 min): fila da Beta 120 + auditoria.

- Jogo: gemeas TEXT+BLOB liquidam 1x (rowcount>=1); vez do FEN vence
  o campo turn divergente; retry de liquidacao incompleta no /state
  (#42); relogio/last_move_time corrompidos reparados sem ressuscitar
  relogio cheio; ritmo clampado (inicial 0 ou 10-7200, incremento
  0-60); fila exige google_sub e presenca bilateral; join recusa
  criador invalido; revanche exige o par original; game_type
  desconhecido 409; abort conta plies validos/FEN; missoes de jogo
  exigem lances validos; /state anonimo nao escreve.
- Social/auth: rate-limit por IP em cadastro/login/promo e moedas
  iniciais travadas 24h p/ presente/doacao (farm de alts);
  auth_version corrompida revoga sessoes; amizade expira em 30 dias
  (500#253 fechado) com teto por destinatario; presente sem duplicar
  pendente e com tetos; desafio com cooldown e futuro expirado;
  clube com cooldown pos-recusa; homoglifos latinos (IPA/small-caps)
  recusados e bio com a mesma regra do nome; guerra com club_a/club_b
  em BLOB via CAST; missao claimed=-1 resgata.
- Frontend: teclado no tabuleiro principal (setas/Enter/Esc/anuncio),
  subarvores ocultas reveladas traduzidas, payload de clube/listas
  com guardas, storage bloqueado sem travar revanche, aria/title nos
  7 idiomas, corrida logout/polls descartada, modais com foco preso,
  poll de ranking sem destruir foco, detalhe do clube retraduz sem
  fetch e letras V/E/D hindi como array.

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta121.db python3 tests/test_beta121_audit.py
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
tpl =__import__ ('i18n_fonte').com_dicionarios (tpl )# Beta 293 (item 6)
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'shell-{SW_V}'in read ('static','sw.js')and f'?v={ASSET_V}'in tpl ,'SW/assets beta121')
check ('body.beta-focus #connection-toast'in tpl ,'regra CSS do Gabriel preservada')
for marker in ('board-kb-cursor','toggleTranslated','loadI18nLanguage',
'sessionGeneration','safeArray','renderActiveClubDetail',
'nav.main-menu','safeStorageGet'):
    check (marker in tpl ,f'template {marker }')
check ('nav.main-menu'in read ('static','capybara-beta.css'),'CSS nav por classe')
check ('board-kb-cursor'in read ('static','capybara-beta.css'),'CSS cursor teclado principal')
check ('by_ip=True'in read ('blueprints','auth.py'),'rate-limit por IP no auth')
check ('CAST(club_a AS INTEGER)'in read ('blueprints','social.py'),'guerra CAST club_a')
check ('_retry_incomplete_settlement'in read ('blueprints','game.py'),'retry #42 no /state')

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
ok(html.includes('handleSquareTap'),'teclado usa handleSquareTap');
ok(!html.includes('nav[aria-label="Menu principal"]'),'seletor nav sem aria-label');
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
import blueprints .game as g 
app =install (xadrez .app );app .testing =True 
START ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
AFTER_E4 ='rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1'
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
def game (gid ,w ,b ,status ='active',gtype ='pvp',fen =None ,turn ='w',history ='[]'):
    with get_db ()as c :
        c .execute ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,status,fen,history,turn,time_initial,time_increment,white_time,black_time,last_move_time,classic_mode) VALUES (?,?,?,?,?,?,?,?,?,180,2,180,180,?,'')",
        (gid ,w ,b ,w ,gtype ,status ,fen or START ,history ,turn ,time .time ()))

ana =client ('b121_ana');bia =client ('b121_bia');caio =client ('b121_caio')

# 1. Vez do FEN vence turn divergente: brancas nao jogam peca preta.
game ('b121turn','b121_ana','b121_bia',fen =AFTER_E4 ,turn ='w',
history ='[{"uci":"e2e4","turn":"w"}]')
limiter ._requests .clear ()
r =ana .post ('/game/b121turn/move',json ={'move':'e7e5'})
check (r .status_code in (400 ,403 ,409 ),f'vez divergente barra lance alheio ({r .status_code })')
limiter ._requests .clear ()
r =bia .post ('/game/b121turn/move',json ={'move':'e7e5'})
check (r .status_code ==200 ,f'vez do FEN joga normal ({r .status_code })')

# 2. game_type desconhecido nao liquida: draw_offer 409.
game ('b121xyz','b121_ana','b121_bia',gtype ='xyz')
limiter ._requests .clear ()
r =ana .post ('/game/b121xyz/draw_offer',json ={'action':'offer'})
check (r .status_code ==409 ,f'game_type xyz draw 409 ({r .status_code })')

# 3. /state anonimo nao repara last_move_time (sem escrita nao autorizada).
game ('b121anon','b121_ana','b121_bia')
with get_db ()as c :
    c .execute ("UPDATE games SET last_move_time='lixo' WHERE id='b121anon'")
anon =app .test_client ();anon .get ('/auth/config');limiter ._requests .clear ()
r =anon .get ('/game/b121anon/state')
row =one ("SELECT last_move_time FROM games WHERE id='b121anon'")
check (r .status_code ==404 and row ['last_move_time']=='lixo',# Beta 159
f'anonimo 404 sem escrever ({r .status_code })')# Beta 159: 404 anti-oraculo
limiter ._requests .clear ()
r =ana .get ('/game/b121anon/state')
row =one ("SELECT last_move_time FROM games WHERE id='b121anon'")
check (r .status_code ==200 and isinstance (row ['last_move_time'],(int ,float )),
'participante repara last_move_time lixo')

# 4. Retry #42: encerrada rated com registro parcial completa no /state.
game ('b121retry','b121_ana','b121_bia',status ='resigned')
with get_db ()as c :
    c .execute ("UPDATE games SET rated=1, winner='white', history='[{\"uci\":\"e2e4\"}]' WHERE id='b121retry'")# Beta 131
    c .execute ("INSERT INTO game_rating_results (game_id, username, kind, old_rating, new_rating, delta, phase) "
    "VALUES ('b121retry','b121_ana','online',500,500,0,'calib2')")
limiter ._requests .clear ()
r =ana .get ('/game/b121retry/state')
n =one ("SELECT count(*) n FROM game_rating_results WHERE game_id='b121retry'")['n']
check (r .status_code ==200 and n ==2 ,f'retry completa liquidacao ({r .status_code } n={n })')
limiter ._requests .clear ()
ana .get ('/game/b121retry/state')
n =one ("SELECT count(*) n FROM game_rating_results WHERE game_id='b121retry'")['n']
check (n ==2 ,'retry nao duplica no poll seguinte')

# 5. Ritmo clampado nos helpers.
check (g ._clamp_time_initial (999999999 )==7200 ,'time_initial teto 7200')
check (g ._clamp_time_initial (-180 )==10 ,'time_initial negativo nao desliga bandeira')
check (g ._clamp_time_initial (0 )==0 ,'time_initial 0 sem relogio')
check (g ._clamp_time_increment (999999 )==60 ,'incremento teto 60')

# 6. Homoglifos latinos + bio com a regra do nome.
check (validate_username ('ɑdmin')is False ,'username ɑdmin recusado')
check (confusable_skeleton ('ᴀdmin')=='admin','esqueleto small-caps = admin')
limiter ._requests .clear ()
r =bia .post ('/profile/bio',json ={'bio':'oi\u2060abc'})
check (r .status_code ==400 ,f'bio com U+2060 recusada ({r .status_code })')
limiter ._requests .clear ()
r =bia .post ('/profile/bio',json ={'bio':'Jogo xadrez.'})
check (r .status_code ==200 ,f'bio legitima aceita ({r .status_code })')

# 7. Amizade expirada (30 dias) nao aceita; vira expired sem cooldown.
with get_db ()as c :
    c .execute ("INSERT INTO friend_requests (sender, recipient, status, created_at) "
    "VALUES ('b121_caio','b121_ana','pending', datetime('now','-31 days'))")
limiter ._requests .clear ()
r =ana .post ('/friends/respond',json ={'sender':'b121_caio','accept':True })
row =one ("SELECT status FROM friend_requests WHERE sender='b121_caio' AND recipient='b121_ana'")
check (r .status_code ==404 and row ['status']=='expired',
f'pedido vencido expira ({r .status_code } {row ["status"]})')

# 8. Missao claimed=-1/completed=2 resgata.
from core .constants import MISSION_DEFINITIONS 
_mid ,_target =MISSION_DEFINITIONS [0 ][0 ],MISSION_DEFINITIONS [0 ][2 ]
with get_db ()as c :
    c .execute ("DELETE FROM missions WHERE username='b121_caio'")
    c .execute ("INSERT INTO missions(username,mission_id,progress,completed,claimed) VALUES('b121_caio',?,?,2,-1)",
    (_mid ,_target ))
limiter ._requests .clear ()
r =caio .post ('/missions/claim',json ={'mission_id':_mid })
row =one ("SELECT claimed FROM missions WHERE username='b121_caio' AND mission_id=?",(_mid ,))
check (r .status_code ==200 and row ['claimed']==1 ,
f'missao claimed=-1 resgata ({r .status_code })')

# 9. Moedas iniciais travadas: presente com saldo inicial recusado.
with get_db ()as c :
    c .execute ("INSERT INTO friend_requests (sender, recipient, status, created_at) "
    "VALUES ('b121_ana','b121_bia','accepted', datetime('now'))")
row =one ("SELECT coins FROM users WHERE username='b121_ana'")
limiter ._requests .clear ()
r =ana .post ('/gifts',json ={'recipient':'b121_bia','item_id':'banner_pawn'})
check (r .status_code in (400 ,403 ,409 )or (row ['coins']or 0 )>100 ,
f'presente com moeda inicial travado ({r .status_code } saldo={row ["coins"]})')

# 10. auth_version corrompida: logout_all grava saneada+1.
with get_db ()as c :
    c .execute ("UPDATE users SET auth_version='lixo' WHERE username='b121_caio'")
limiter ._requests .clear ()
r =caio .post ('/account/logout_all',json ={})
row =one ("SELECT auth_version FROM users WHERE username='b121_caio'")
check (r .status_code ==200 and row ['auth_version']==2 ,
f'auth_version lixo vira 2 ({r .status_code } {row ["auth_version"]})')

print ()
if errors :
    print ('FALHAS:',len (errors ))
    for e in errors :print (' -',e )
    sys .exit (1 )
print ('BETA121 OK')
