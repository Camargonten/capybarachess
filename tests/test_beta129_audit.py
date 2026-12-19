"""Beta 129 (revisao continua 15 min): auth/jogo/social/frontend/tools.

500#4/#5/#6 senha com parser; #7 cadastro sem scrypt duplicado;
#15 spraying por IP; #31 logout CSRF; #36 Clear-Site-Data; #46/#47
origem/CSP; #61 PKCE; #62/#63/#70/#72 Google; #85/#87/#88/#89/#90
config/deploy; #106 graca relogio; #112 takeback; #113/#114 empate
bot; #126/#137 missoes; #135/#136 selo; #152/#153 elegibilidade;
#161/#163 fila; #169 lease; #176 random; #183 move encerrada;
#189 cache analise; #252 saldo; #256 amigos; #268/#271/#273/#274/
#281/#285/#288/#290/#291/#300 clube; #384/#385/#390/#391/#393/#394
banco; #405/#407/#408/#409/#410/#412/#418 ferramentas;
#478/#479/#484/#496 frontend.

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta129.db python3 tests/test_beta129_audit.py
"""
import os ,sys 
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
check (f'shell-{SW_V}'in read ('static','sw.js')and f'?v={ASSET_V}'in tpl ,'SW/assets beta129')
check ('body.beta-focus #connection-toast'in tpl ,'regra CSS do Gabriel preservada')
for phrase in ('Você não pode curtir a própria mensagem.','Membro não encontrado.',
'Mensagem inválida.'):
    check (phrase in tpl ,f'frase beta129: {phrase [:30 ]}')
check ('maxlength="500"'in tpl and 'maxlength="400"'in tpl ,'maxlength chats (500#273)')
# Ciclo 4 (c): Promise.allSettled saiu; logout aguarda a fila + POST e
# confirma o ok antes de limpar a tela (mais forte, Ciclos 1/3).
check ('async function logout(nextUrl'in tpl
and "await fetch('/logout'"in tpl
and 'if (!_logoutRes || !_logoutRes.ok)'in tpl ,
'logout aguarda POST e confirma antes de limpar (500#478)')
check ('if (!res.ok) throw'in tpl ,'logoutAll so recarrega com ok (500#479)')
check ('profileNameBusy'in tpl and 'profileBioBusy'in tpl 
and 'profileSaveBusy'not in tpl ,'busy separado perfil (500#484)')
check ('_normLang'in tpl ,'idioma normalizado no boot (500#496)')
check ('state.white_display_name || state.white_user'in tpl ,'display amigo (500#256)')
check (not os .path .exists (os .path .join (ROOT ,'settings.json')),'settings.json fora da raiz (500#418)')
check ('code_challenge_method'in read ('xadrez.py'),'PKCE S256 (500#61)')
check ('ADMIN_USERS'in read ('render.yaml')and 'ADM_PROMO_CODE'in read ('render.yaml'),
'render.yaml sync false (500#90)')
check ('requests: transporte HTTP do Authlib'in read ('requirements.txt'),
'requests documentado (500#412)')

# 1. Unidades: senha, throttle, relogio, lease, missoes, selo, analise.
from werkzeug .security import generate_password_hash 
from core .security import verify_password ,LoginThrottle 
check (verify_password ('pbkdf2:sha256:abc$salt$00','x')==(False ,False ,False ),
'hash malformado fail-closed sem 500 (500#5)')
check (verify_password ('scrypt:1073741824:8:1$salt$'+'ab'*32 ,'x')[0 ]is False ,
'scrypt gigante recusado sem executar (500#5)')
check (verify_password ('pbkdf2:sha256:999999999$salt$'+'ab'*32 ,'x')[0 ]is False ,
'pbkdf2 gigante recusado (500#5)')
weak =generate_password_hash ('Trilha!987',method ='pbkdf2:sha256:1000')
check (verify_password (weak ,'Trilha!987')==(True ,True ,True ),
'pbkdf2 fraco valida e migra (500#4)')
strong =generate_password_hash ('Trilha!987',method ='scrypt')
check (verify_password (strong ,'Trilha!987')==(True ,False ,True )
and verify_password (strong ,'errada')[0 ]is False ,'scrypt forte nao migra')
check (verify_password ('legado123','legado123')==(True ,True ,False )
and verify_password ('legado123','outra')==(False ,True ,False ),
'legado compara e migra; falha barata sinalizada (500#6)')

th =LoginThrottle ()
for i in range (60 ):
    th .record_failure ('1.2.3.4',f'nick{i }')
check (th .is_blocked ('1.2.3.4','outro')and th .retry_after ('1.2.3.4','outro')>0 ,
'spraying por IP bloqueia + retry_after (500#15)')
th .reset ('1.2.3.4','nick0')
check (th .is_blocked ('1.2.3.4','outro'),'sucesso nao zera balde IP (500#15)')

import xadrez 
from _csrf_client import install 
from core .db import get_db 
from core .security import limiter ,login_throttle 
app =install (xadrez .app );app .testing =True 

from blueprints .game import (_capped_clock ,_release_bot_thinking ,
_claim_bot_thinking ,_bot_thinking_active ,
award_bot_seal_if_earned ,_cached_analysis )
check (_capped_clock (-0.4 )==-0.4 and _capped_clock (-99 )==-0.5 ,
'debito da graca preservado com piso -0,5 (500#106)')
tok =_claim_bot_thinking ('b129lease')
_release_bot_thinking ('b129lease','token-errado')
check (_bot_thinking_active ('b129lease'),'lease alheia nao libera (500#169)')
_release_bot_thinking ('b129lease',tok )
check (not _bot_thinking_active ('b129lease'),'dono libera a lease')

def client (u ,google =False ):
    c =app .test_client ();c .get ('/auth/config');limiter ._requests .clear ()
    r =c .post ('/register',json ={'username':u ,'password':'Trilha!987'})
    assert r .status_code ==200 ,(u ,r .status_code ,r .get_json ())
    if google :
        with get_db ()as conn :
            conn .execute ("UPDATE users SET google_sub=? WHERE username=?",(f'sub-{u }',u ))
    limiter ._requests .clear ();return c 

ana =client ('Ana129',google =True )
bia =client ('b129_bia',google =True )
cid =client ('b129_cid',google =True )
START ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'

# Cadastro duplicado nao paga scrypt (500#7): conta chamadas.
import blueprints .auth as auth_mod 
_calls =[]
# Beta 137: generate_password_hash saiu do blueprint; o cadastro
# chama hash_password (core.security, importado em blueprints.auth).
_orig_gen =auth_mod .hash_password 
auth_mod .hash_password =lambda *a ,**k :(_calls .append (1 ),_orig_gen (*a ,**k ))[1 ]
try :
    dup =app .test_client ();dup .get ('/auth/config');limiter ._requests .clear ()
    r =dup .post ('/register',json ={'username':'ana129','password':'Trilha!987'})
finally :
    auth_mod .hash_password =_orig_gen 
check (r .status_code ==409 and not _calls ,
f'cadastro duplicado 409 sem scrypt ({r .status_code }, {len (_calls )}) (500#7)')

# Login hash malformado 401 (nao 500) e fraco migra.
with get_db ()as conn :
    conn .execute ("UPDATE users SET password='pbkdf2:sha256:abc$salt$00' WHERE username='b129_cid'")
limiter ._requests .clear ();login_throttle ._failures .clear ()
c2 =app .test_client ();c2 .get ('/auth/config')
r =c2 .post ('/login',json ={'username':'b129_cid','password':'Trilha!987'})
check (r .status_code ==401 ,f'login hash malformado 401 ({r .status_code }) (500#5)')
with get_db ()as conn :
    conn .execute ("UPDATE users SET password=? WHERE username='b129_cid'",(weak ,))
limiter ._requests .clear ();login_throttle ._failures .clear ()
r =c2 .post ('/login',json ={'username':'b129_cid','password':'Trilha!987'})
with get_db ()as conn :
    stored =conn .execute ("SELECT password FROM users WHERE username='b129_cid'").fetchone ()['password']
check (r .status_code ==200 and stored .startswith ('scrypt:'),
'login fraco migra p/ scrypt (500#4)')

# Logout sem CSRF (aba velha) + Clear-Site-Data; /auth/me sem.
limiter ._requests .clear ()
raw =app .test_client ()
with raw .session_transaction ()as sess :
    sess ['username']='Ana129'
r =raw .post ('/logout')
check (r .status_code ==200 and 'Clear-Site-Data'in r .headers ,
f'logout aba velha 200 + Clear-Site-Data ({r .status_code }) (500#31/#36)')
limiter ._requests .clear ()
r =app .test_client ().get ('/auth/me')
check (r .status_code ==401 and 'Clear-Site-Data'not in r .headers ,
'/auth/me invalido sem Clear-Site-Data (500#36)')

# Origem http em https + CSP estreita.
limiter ._requests .clear ()
r =ana .post ('/profile/settings',json ={'colorblind_mode':True },
headers ={'Origin':'http://localhost'},base_url ='https://localhost')
check (r .status_code ==403 ,f'Origin http em https 403 ({r .status_code }) (500#46)')
csp =ana .get ('/auth/config').headers .get ('Content-Security-Policy','')
check ("img-src 'self' data: blob:"in csp and 'jquery-3.7.1.min.js'in csp 
and 'https:;'not in csp .split ('img-src')[1 ].split (';')[0 ],
'CSP caminhos exatos + img fechado (500#47)')

# Selo: convidado/catalogo/bot_number.
import json as _json 
hist1 =_json .dumps ([{'uci':'e2e4','san':'e4'}])
with get_db ()as conn :
    for i in range (3 ):
        conn .execute (
        "INSERT INTO games (id,white_user,black_user,creator_user,game_type,"
        "status,winner,fen,history,turn,bot_number,bot_seal) VALUES "
        "(?,'Convidado_x','Bot:Capivarao','Convidado_x','bot','resigned',"
        "'white',?,'w',1,'C')".replace ("'w',1","?, 'w',1"),
        (f'b129seal{i }',START ,hist1 ))
        conn .execute (
        "INSERT INTO games (id,white_user,black_user,creator_user,game_type,"
        "status,winner,fen,history,turn,bot_number,bot_seal) VALUES "
        "(?,'Ana129','Bot:Capivarao','Ana129','bot','resigned','white',"
        "?,?,'w',2,'C')",(f'b129sealB{i }',START ,hist1 ))
    check (award_bot_seal_if_earned (conn ,'Convidado_x','C')is False ,
    'convidado nao ganha selo (500#135)')
    check (award_bot_seal_if_earned (conn ,'Ana129','XX')is False ,
    'selo fora do catalogo nao conta (500#136)')
    check (award_bot_seal_if_earned (conn ,'Ana129','C')is False ,
    'bot_number divergente do selo nao conta (500#136)')

    # Missoes: vitoria curta nao conta wins; SAN falso nao conta captura.
from blueprints .game import update_missions_progress 
with get_db ()as conn :
    done =update_missions_progress (
    conn ,'Ana129','blitz',500 ,'win','white','timeout',
    [{'uci':'e2e4','san':'xxxx','turn':'w'}],game_id ='b129miss1')
check (done ==[],f'vitoria <10 plies sem missao de vitoria {done } (500#126)')

# Cache analise soma errada recalcula (None).
from core .analysis import PRECISION_VERSION ,CATEGORIES ,analysis_cache_versions 
payload ={'precision_version':PRECISION_VERSION ,**analysis_cache_versions (),# Beta 137
'history_hash':None ,
'moves':[{'category':'melhor','accuracy':90 ,'win_before':50 ,
'win_after':50 ,'uci':'e2e4'}],
'positions':[{'win_white':50 ,'cp':0 ,'mate':None }]*2 ,
'accuracy':{'white':90 ,'black':None },
'counts':{'white':{'melhor':5 },'black':{}},
'categories':{}}
with get_db ()as conn :
    conn .execute ("INSERT INTO game_analysis (game_id,history_len,payload) "
    "VALUES ('b129an',1,?)",(_json .dumps (payload ),))
    check (_cached_analysis (conn ,'b129an',1 )is None ,
    'cache contagem nao fecha recalcula (500#189)')
    payload ['counts']={'white':{'melhor':1 },'black':{}}
    conn .execute ("UPDATE game_analysis SET payload=? WHERE game_id='b129an'",
    (_json .dumps (payload ),))
    check (_cached_analysis (conn ,'b129an',1 )is not None ,
    'cache contagem certa serve (controle)')

    # Move idempotente em partida encerrada nao e sucesso (500#183).
fen_mate ='rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3'
hist_mate =_json .dumps ([{'uci':'f2f3','san':'f3','turn':'w'},
{'uci':'e7e5','san':'e5','turn':'b'},
{'uci':'g2g4','san':'g4','turn':'w'},
{'uci':'d8h4','san':'Qh4#','turn':'b'}])
with get_db ()as conn :
    conn .execute (
    "INSERT INTO games (id,white_user,black_user,creator_user,game_type,"
    "status,winner,fen,history,turn,bot_number) VALUES ('b129mate',"
    "'Ana129','Bot:X','Ana129','bot','checkmate','black',?,?,'w',1)",
    (fen_mate ,hist_mate ))
limiter ._requests .clear ()
r =ana .post ('/game/b129mate/move',json ={'username':'Ana129','move':'g2g4'})
check (r .status_code ==400 ,f'move reenviado encerrada 400 ({r .status_code }) (500#183)')

# Empate bot ganhando K+Q x K recusa (500#114).
fen_kq ='8/8/8/8/8/4k3/7q/4K3 w - - 0 1'
hist10 =_json .dumps ([{'uci':u ,'san':u ,'turn':t }for u ,t in 
[('e2e4','w'),('e7e5','b')]*5 ])
with get_db ()as conn :
    conn .execute (
    "INSERT INTO games (id,white_user,black_user,creator_user,game_type,"
    "status,fen,history,turn,bot_number,last_move_time) VALUES "
    "('b129draw','Ana129','Bot:X','Ana129','bot','active',?,?,'w',1,?)",
    (fen_kq ,hist10 ,__import__ ('time').time ()))
limiter ._requests .clear ()
r =ana .post ('/game/b129draw/draw_offer',json ={'action':'offer'})
check (r .status_code ==200 and (r .get_json ()or {}).get ('accepted')is False ,
f'bot K+Q recusa empate ({r .get_json ()}) (500#114)')

# Fila: poll nao apaga vaga do oponente (500#161); waiting proprio (163).
with get_db ()as conn :
    conn .execute ("INSERT INTO ranked_queue (username,rating,time_control,status,game_id) "
    "VALUES ('Ana129',400,'180,2','matched','b129fila')")
    conn .execute ("INSERT INTO ranked_queue (username,rating,time_control,status,game_id) "
    "VALUES ('b129_bia',400,'180,2','matched','b129fila')")
limiter ._requests .clear ()
r =ana .get ('/matchmaking/ranked/status')
with get_db ()as conn :
    rows =conn .execute ("SELECT username FROM ranked_queue WHERE game_id='b129fila'").fetchall ()
check ([x ['username']for x in rows ]==['b129_bia'],
'poll apaga so a propria vaga (500#161)')
with get_db ()as conn :
    conn .execute ("DELETE FROM ranked_queue")
    conn .execute (
    "INSERT INTO games (id,creator_user,creator_color,game_type,status,fen,"
    "history,turn) VALUES ('b129wait','Ana129','random','pvp','waiting',"
    "?,'[]','w')",(START ,))
limiter ._requests .clear ()
r =ana .post ('/matchmaking/ranked/join',json ={'time_control':'180,2'})
with get_db ()as conn :
    st =conn .execute ("SELECT status FROM games WHERE id='b129wait'").fetchone ()['status']
    conn .execute ("DELETE FROM ranked_queue WHERE username='Ana129'")
check (st =='aborted',f'entrar na fila aborta waiting proprio ({st }) (500#163)')

# Join criador sem Google (500#153) e revanche solicitante sem Google (152).
with get_db ()as conn :
    conn .execute ("UPDATE users SET google_sub=NULL WHERE username='b129_cid'")
    conn .execute (
    "INSERT INTO games (id,creator_user,creator_color,game_type,status,fen,"
    "history,turn,rated) VALUES ('b129join','b129_cid','random','pvp',"
    "'waiting',?,'[]','w',1)",(START ,))
limiter ._requests .clear ()
r =ana .post ('/game/b129join/join',json ={'username':'Ana129'})
check (r .status_code ==409 ,f'join criador sem Google 409 ({r .status_code }) (500#153)')
with get_db ()as conn :
    conn .execute (
    "INSERT INTO games (id,white_user,black_user,creator_user,game_type,"
    "status,winner,fen,history,turn) VALUES ('b129rem','b129_cid',"
    "'Ana129','b129_cid','pvp','resigned','black',?,'[]','w')",(START ,))
    cur =conn .execute (
    "INSERT INTO rematch_requests (game_id,requester,opponent,status) "
    "VALUES ('b129rem','b129_cid','Ana129','pending')")
    rem_id =cur .lastrowid 
limiter ._requests .clear ()
r =ana .post ('/game/rematch/respond',json ={'request_id':rem_id ,'accept':True })
check (r .status_code ==404 ,f'revanche solicitante sem Google 404 ({r .status_code }) (500#152)')

# Clube: fluxo completo dos itens sociais.
limiter ._requests .clear ()
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins=5000 WHERE username='Ana129'")
r =ana .post ('/clubs/create',json ={'name':'Clube129','description':'x',
'privacy':'private_password',
'password':'segredo129'})
club_id =(r .get_json ()or {}).get ('club_id')
check (r .status_code ==200 and club_id ,f'clube criado ({r .status_code } {r .get_json ()})')
check ((r .get_json ()or {}).get ('coins_remaining')==4400 ,'saldo fundacao relido (500#252)')
# banido nao testa senha (268)
with get_db ()as conn :
    conn .execute ("INSERT INTO club_bans (club_id,username,banned_by) VALUES (?,'b129_bia','Ana129')",(club_id ,))
limiter ._requests .clear ()
r =bia .post ('/clubs/join',json ={'club_id':club_id ,'password':'errada'})
check ('banido'in ((r .get_json ()or {}).get ('error')or ''),
f'banido ve ban antes da senha ({r .get_json ()}) (500#268)')
with get_db ()as conn :
    conn .execute ("DELETE FROM club_bans WHERE club_id=?",(club_id ,))
    conn .execute ("UPDATE clubs SET recruiting_open=0 WHERE id=?",(club_id ,))
    # convite entra fechado (290); join direto nao
limiter ._requests .clear ()
r =ana .post (f'/clubs/{club_id }/invite',json ={'username':'B129_BIA'})
check (r .status_code ==200 ,f'convite caixa trocada ({r .status_code } {r .get_json ()})')
inv_id =(r .get_json ()or {}).get ('invite_id')
limiter ._requests .clear ()
r =bia .post (f'/clubs/invites/{inv_id }/respond',json ={'accept':True })
check (r .status_code ==200 ,f'convite entra com recrutamento fechado ({r .status_code } {r .get_json ()}) (500#290)')
# nao-membro nao le internos (271)
with get_db ()as conn :
    conn .execute ("INSERT INTO club_polls (club_id,question,options,created_by) "
    "VALUES (?,'Segredo?','[\"a\",\"b\"]','Ana129')",(club_id ,))
    conn .execute ("INSERT INTO club_calendar_events (club_id,title,starts_at,created_by) "
    "VALUES (?,'Evento',datetime('now','+30 days'),'Ana129')",(club_id ,))# Beta 131: janela bilateral de eventos
    conn .execute ("INSERT INTO club_calendar_events (club_id,title,starts_at,created_by) "
    "VALUES (?,'Lixo','zzz','Ana129')",(club_id ,))
    conn .execute ("UPDATE clubs SET privacy='public' WHERE id=?",(club_id ,))
limiter ._requests .clear ()
r =cid .get (f'/clubs/{club_id }');d =r .get_json ()or {}
extra =d .get ('extra')or {}
check (extra .get ('polls')==[]and extra .get ('events')==[]
and d .get ('challenges')==[],
f'nao-membro sem internos polls={extra .get ("polls")} (500#271)')
limiter ._requests .clear ()
r =ana .get (f'/clubs/{club_id }');d =r .get_json ()or {}
ev =(d .get ('extra')or {}).get ('events')or []
check (len (ev )==1 and ev [0 ]['title']=='Evento',
f'evento corrompido nao esconde real {ev } (500#300)')
# mensagem longa (273), curtir propria (288), role noop (281), mute 404 (285)
limiter ._requests .clear ()
r =ana .post (f'/clubs/{club_id }/message',json ={'content':'x'*401 })
check (r .status_code ==400 ,f'mensagem clube longa 400 ({r .status_code }) (500#273)')
limiter ._requests .clear ()
r =ana .post (f'/clubs/{club_id }/message',json ={'content':'ola clube'})
msg_id =(r .get_json ()or {}).get ('message_id')
limiter ._requests .clear ()
r =ana .post (f'/clubs/{club_id }/messages/{msg_id }/like',json ={})
check (r .status_code ==403 ,f'curtir propria 403 ({r .status_code }) (500#288)')
limiter ._requests .clear ()
r =bia .post (f'/clubs/{club_id }/messages/{msg_id }/like',json ={})
check (r .status_code ==200 ,'curtir alheia ok (controle)')
with get_db ()as conn :
    n_events =conn .execute ("SELECT COUNT(*) AS n FROM club_events WHERE club_id=? AND kind='role'",(club_id ,)).fetchone ()['n']
limiter ._requests .clear ()
r =ana .post (f'/clubs/{club_id }/members/role',json ={'username':'b129_bia','role':'member'})
with get_db ()as conn :
    n2 =conn .execute ("SELECT COUNT(*) AS n FROM club_events WHERE club_id=? AND kind='role'",(club_id ,)).fetchone ()['n']
check (r .status_code ==200 and n2 ==n_events ,'role noop sem evento (500#281)')
limiter ._requests .clear ()
r =ana .post (f'/clubs/{club_id }/members/mute',json ={'username':'ninguem129','hours':1 })
check (r .status_code ==404 ,f'mute inexistente 404 ({r .status_code }) (500#285)')
# max_members corrompido (291)
with get_db ()as conn :
    conn .execute ("UPDATE clubs SET max_members=-5, recruiting_open=1 WHERE id=?",(club_id ,))
limiter ._requests .clear ()
r =ana .post (f'/clubs/{club_id }/settings',json ={'max_members':50 })
check (r .status_code ==200 ,f'settings recupera cap corrompido ({r .status_code } {r .get_json ()}) (500#291)')
with get_db ()as conn :
    conn .execute ("UPDATE clubs SET max_members=0 WHERE id=?",(club_id ,))
limiter ._requests .clear ()
r =ana .post (f'/clubs/{club_id }/settings',json ={'max_members':51 })
check (r .status_code ==400 ,'cap zero nao libera 51 gratis (500#291)')
# silenciado nao cria desafio (274)
with get_db ()as conn :
    conn .execute ("UPDATE club_members SET muted_until='2999-01-01 00:00:00' "
    "WHERE club_id=? AND username='b129_bia'",(club_id ,))
limiter ._requests .clear ()
r =bia .post (f'/clubs/{club_id }/challenge',json ={'time_control':'180,2','mode':'blitz'})
check (r .status_code ==403 ,f'silenciado sem desafio ({r .status_code }) (500#274)')

# Amigos active_games identidade (256) + mensagem longa (273)
with get_db ()as conn :
    conn .execute ("INSERT INTO friend_requests (sender,recipient,status) "
    "VALUES ('Ana129','b129_bia','accepted')")
    conn .execute ("UPDATE users SET display_name='Bia Linda' WHERE username='b129_bia'")
    conn .execute (
    "INSERT INTO games (id,white_user,black_user,creator_user,game_type,"
    "status,fen,history,turn) VALUES ('b129amiga','b129_bia','Ana129',"
    "'b129_bia','pvp','active',?,'[]','w')",(START ,))
limiter ._requests .clear ()
r =ana .get ('/friends/active_games');games =(r .get_json ()or {}).get ('games')or []
g =next ((x for x in games if x ['game_id']=='b129amiga'),{})
check (g .get ('white_user')=='b129_bia'and g .get ('white_display_name')=='Bia Linda',
f'active_games identidade+display {g } (500#256)')
limiter ._requests .clear ()
r =ana .post ('/messages',json ={'sender':'Ana129','recipient':'b129_bia','content':'y'*501 })
check (r .status_code ==400 ,f'mensagem amigo longa 400 ({r .status_code } {r .get_json ()}) (500#273)')

# Tools: livro DEL + atomico; puzzles corrompido.
sys .path .insert (0 ,os .path .join (ROOT ,'tools'))
import tempfile ,pathlib 
import build_opening_book as bob 
with tempfile .TemporaryDirectory ()as td :
    src =pathlib .Path (td )
    for letter in 'abcde':
        (src /f'{letter }.tsv').write_text (
        'eco\tname\tpgn\nA00\tTeste\x7fDEL\te4\nA00\tOk\te4 e5\n',
        encoding ='utf-8')
    positions ,named ,stats =bob .build (src )
    check (stats ['invalid']==5 and len (named )==1 ,
    f'livro rejeita DEL no nome {stats } (500#407)')
check ('tmp.replace(args.output)'in read ('tools','build_opening_book.py'),
'livro escrita atomica (500#405)')
check ('os.replace(tmp, output)'in read ('tools','generate_puzzles.py')
and 'os.replace(tmp, output)'in read ('tools','generate_gambits.py'),
'geradores atomicos (500#409)')
import re as _re 
check (not _re .search (r'^\s*assert ',read ('tools','generate_puzzles.py'),_re .M )
and not _re .search (r'^\s*assert ',read ('tools','generate_gambits.py'),_re .M ),
'geradores sem assert (500#410)')

# Banco: permissoes sqlite 0600 (385)
db_path =os .environ .get ('DATABASE_PATH','')
if db_path and os .path .exists (db_path ):
    mode =os .stat (db_path ).st_mode &0o777 
    check (mode ==0o600 ,f'sqlite 0600 ({oct (mode )}) (500#385)')

    # Pool PG com fakes: cursor fechado, rowcount executemany, release 1x.
from core .db_postgres import PGConnection ,PostgresPool 
class _FakeRawCursor :
    description =None ;rowcount =-1 
    def __init__ (self ):self .closed =False 
    def execute (self ,sql ,params =()):pass 
    def fetchone (self ):return None 
    def fetchall (self ):return []
    def close (self ):self .closed =True 
class _FakeRaw :
    closed =False ;status =1 
    def __init__ (self ):self .cursors =[]
    def cursor (self ):
        c =_FakeRawCursor ();self .cursors .append (c );return c 
    def commit (self ):pass 
    def rollback (self ):pass 
_pool =object .__new__ (PostgresPool )
_pool ._last_used ={};_pool ._released_ids =set ()
import threading as _th 
_pool ._slots =_th .BoundedSemaphore (1 );_pool ._slots .acquire ()
class _FakeInnerPool :
    def __init__ (self ):self .puts =0 
    def putconn (self ,raw ,close =False ):self .puts +=1 
_pool ._pool =_FakeInnerPool ()
_raw =_FakeRaw ()
_conn =PGConnection (_raw ,_pool )
_cur =_conn .execute ("SELECT 1")
check (len (_conn ._cursors )==1 ,'cursor PG rastreado (500#391)')
_conn .close ();_conn .close ()
check (_raw .cursors [0 ].closed and _pool ._pool .puts ==1 ,
'close fecha cursor e libera 1x (500#391/#393)')
_pool .release (_raw )
check (_pool ._pool .puts ==1 ,'release direto repetido nao corrompe pool (500#393)')
import core .db_postgres as _pg 
_orig_batch =_pg .psycopg2 .extras .execute_batch 
_pg .psycopg2 .extras .execute_batch =lambda cur ,sql ,rows ,page_size =500 :None 
try :
    _c2 =_pg .PGCursor (_FakeRawCursor ())
    _c2 .executemany ("INSERT INTO users (username) VALUES (?)",[('a',),('b',)])
    check (_c2 .rowcount ==2 and _c2 .lastrowid is None ,
    'executemany rowcount comparavel (500#390)')
finally :
    _pg .psycopg2 .extras .execute_batch =_orig_batch 
check ('statement_timeout=30000'in read ('core','db_postgres.py'),
'timeouts PG no pool (500#394)')

limiter ._requests .clear ()
r =ana .get ('/health')
check (r .status_code ==200 and f'{APP_VERSION}'in r .get_data (as_text =True ),'health beta131')
check (ana .get ('/').status_code ==200 ,'home 200')

print ()
if errors :
    print (f'{len (errors )} FALHA(S)');sys .exit (1 )
print ('beta129 ok')
