"""Beta 134 (revisao continua): jogo/social/conta/frontend/infra.

500#82 ADM curto recusado; #98 Procfile=Dockerfile; #138/#172/#173
ja corrigidos (evidencia); #143/#192 state autoriza antes de
avatar/ratings; #162 fila refresca rating/faixa; #167 mission_awards
unico parcial; #223/#224 lockout clube por IP+alvo; #228 clube
privado sem metadados na lista; #249 cancelar presente; #250 aceite
fora do catalogo (evidencia); #264 ranking sem calibrated; #422 CI
sobe container; #431 logout limpa dados locais da conta; #472
Estudos lazy. 300#36 consulta morta; #46 resolve sem parametros;
300#222 lazy. Parciais provados: 500#32 (senha), #92/#95, #498, #499.
Novo: reset/delete com Clear-Site-Data (residuo 500#36).

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta134.db python3 tests/test_beta134_audit.py
"""
import os ,sys ,re ,subprocess 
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
check (f'shell-{SW_V}'in read ('static','sw.js')and f'?v={ASSET_V}'in tpl ,'SW/assets beta134')
check ('body.beta-focus #connection-toast'in tpl ,'regra CSS do Gabriel preservada')
# Infra: Procfile x Dockerfile, CI, dependabot
proc =read ('Procfile');dock =read ('Dockerfile')
_flags =lambda s :re .sub (r'\s+',' ',s .rsplit ('gunicorn',1 )[1 ].split ('app:app')[0 ].replace ('${PORT:-10000}','PORT').replace ('$PORT','PORT').replace ('\\"','')).strip (' "')  # Mescla Beta 344: Dockerfile (343) valida PORT e liga em $PORT
check (_flags (proc )==_flags (dock ),'Procfile e Dockerfile com mesmas flags/porta (500#98)')
ci =read ('.github','workflows','deploy.yml')
check ('permissions:'in ci and 'contents: read'in ci and 'docker run'in ci 
and '/health'in ci and 'docker logs'in ci ,'CI permissoes + container health (500#422/#95 parcial)')
check (os .path .exists (os .path .join (ROOT ,'.github','dependabot.yml')),'dependabot semanal (500#92 parcial)')
# Frontend estrutural
check ('function clearUserLocalData'in tpl and 'capybara-guide-${eventName}-'in tpl 
and 'clearUserLocalData(userData.username)'in tpl ,
'logout limpa dados locais so da conta (500#431)')
check ('<script src="/static/capybara-puzzles.js'not in tpl 
and '<script src="/static/capybara-gambits.js'not in tpl 
and 'openStudiesLazy'in tpl and f'capybara-puzzles.js?v={ASSET_V}'in tpl ,
'Estudos lazy, fora do head (500#472/300#222)')
sw =read ('static','sw.js')
check ('capybara-puzzles.js'not in sw .split ('APP_SHELL')[1 ].split ('];')[0 ],
'SW nao pre-baixa puzzles/gambitos')
check (tpl .count ('role="tablist"')>=3 and tpl .count ('role="tab"')>=6 ,
'abas com roles (500#498 parcial)')
check (tpl .count ('aria-label=')>=16 ,'inputs com aria-label (500#499 parcial)')
check ('Você trocou de conta: {from} para {to}'in tpl and 'previous_username'in tpl ,
'toast troca de conta (500#32 parcial)')
game_src =read ('blueprints','game.py')
check ('def resolve_game_actor(conn=None, game_id=None, row=None)'in game_src ,
'resolve_game_actor ciente da partida (500#154, substitui 300#46)')
check ("mode == 'bot' and authenticated_username"not in game_src 
and 'SELECT 1 FROM users'in game_src ,
'consulta calibrated morta removida (300#36)')

# 500#82: ADM curto recusado, longo aceito (subprocesso, env propria)
for code ,esperado in [('curto12345678',False ),('codigo-longo-de-teste-134',True )]:
    env =dict (os .environ ,ADM_PROMO_CODE =code ,DATABASE_PATH ='/tmp/beta134-adm.db')
    out =subprocess .run ([sys .executable ,'-c',
    'from core.constants import PROMO_CODES; print(sorted(PROMO_CODES))'],
    capture_output =True ,text =True ,cwd =ROOT ,env =env )
    check ((code in out .stdout )==esperado ,f'ADM_PROMO_CODE {len (code )} chars aceito={esperado } (500#82)')

import xadrez 
from core .db import get_db ,init_db 
from core .security import limiter ,club_join_failures 
from _csrf_client import install as _install 
app =_install (xadrez .app )
PW ='senha-teste-134'
def reg (name ):
    c =app .test_client ()
    c .post ('/register',json ={'username':name ,'password':PW })
    with get_db ()as conn :
        conn .execute ("UPDATE users SET google_sub=?, google_email=?, calibrated=1, coins=5000 WHERE username=?",
        (f'sub-{name }',f'{name }@example.com',name ))
    return c 
ana ,bia ,caio =reg ('Ana134'),reg ('Bia134'),reg ('Caio134')
limiter ._requests .clear ()

# 500#32: login de outra conta avisa previous_username; mesmo nao
r =ana .post ('/login',json ={'username':'Bia134','password':PW })
check ((r .get_json ()or {}).get ('previous_username')=='Ana134','login troca avisa conta anterior (500#32)')
r =ana .post ('/login',json ={'username':'Bia134','password':PW })
check ('previous_username'not in (r .get_json ()or {}),'login mesma conta sem aviso (500#32)')
ana .post ('/login',json ={'username':'Ana134','password':PW })
limiter ._requests .clear ()

# 500#264: ranking sem calibrated
with get_db ()as conn :
    conn .execute ("UPDATE users SET calibrated=0 WHERE username='Caio134'")
r =ana .get ('/ranking/online')
players =(r .get_json ()or {}).get ('players')or (r .get_json ()or {}).get ('ranking')or []
check (r .status_code ==200 and all ('calibrated'not in p for p in players ),
f'ranking sem calibrated ({r .status_code }, {len (players )} jogadores) (500#264)')

# 500#228: clube privado na lista sem metadados p/ nao-membro
with get_db ()as conn :
    cur =conn .execute ("INSERT INTO clubs (name, description, leader, tag, slogan, xp, trophies, privacy, member_count) "
    "VALUES ('Secreto134','desc interna','Ana134','SEC','slogan interno',999,7,'private_approval',1)")
    priv_id =cur .lastrowid 
    conn .execute ("INSERT INTO club_members (club_id, username, role) VALUES (?, 'Ana134', 'leader')",(priv_id ,))
limiter ._requests .clear ()
def club_payload (client ):
    resp =client .get ('/clubs/list')
    data =resp .get_json ()or {}
    clubs =data .get ('clubs')if isinstance (data ,dict )else data 
    return next ((c for c in (clubs or [])if c .get ('id')==priv_id ),{})
estranho =club_payload (bia );membro =club_payload (ana )
check (estranho and not estranho .get ('description')and not estranho .get ('leader')
and not estranho .get ('xp')and estranho .get ('name')=='Secreto134',
'clube privado sem metadados p/ nao-membro (500#228)')
check (membro .get ('description')=='desc interna'and membro .get ('leader')=='Ana134',
'membro ve metadados do clube privado (500#228)')

# 500#249: presente cancela com estorno unico; 500#250 fora do catalogo
with get_db ()as conn :
    conn .execute ("INSERT INTO friend_requests (sender, recipient, status) VALUES ('Ana134','Bia134','accepted')")
    coins0 =conn .execute ("SELECT coins FROM users WHERE username='Ana134'").fetchone ()['coins']
limiter ._requests .clear ()
r =ana .post ('/gifts',json ={'recipient':'Bia134','item_id':'frame_oak','message':'oi'})
gift_id =(r .get_json ()or {}).get ('gift_id')
check (r .status_code ==200 and gift_id ,f'presente devolve gift_id ({r .status_code }) (500#249)')
r =bia .post ('/gifts/cancel',json ={'gift_id':gift_id })
check (r .status_code ==404 ,'destinatario nao cancela presente (500#249)')
r =ana .post ('/gifts/cancel',json ={'gift_id':gift_id })
with get_db ()as conn :
    coins1 =conn .execute ("SELECT coins FROM users WHERE username='Ana134'").fetchone ()['coins']
check (r .status_code ==200 and coins1 ==coins0 ,f'cancelar estorna uma vez ({r .status_code }) (500#249)')
r =ana .post ('/gifts/cancel',json ={'gift_id':gift_id })
with get_db ()as conn :
    coins2 =conn .execute ("SELECT coins FROM users WHERE username='Ana134'").fetchone ()['coins']
check (r .status_code ==404 and coins2 ==coins0 ,'segundo cancel sem estorno duplo (500#249)')
with get_db ()as conn :
    cur =conn .execute ("INSERT INTO gift_requests (sender, recipient, item_id, item_price, fee, status) "
    "VALUES ('Ana134','Bia134','item_inexistente',100,50,'pending')")
    bad_gift =cur .lastrowid 
    coins_b =conn .execute ("SELECT coins FROM users WHERE username='Ana134'").fetchone ()['coins']
limiter ._requests .clear ()
r =bia .post ('/gifts/respond',json ={'gift_id':bad_gift ,'accept':True })
with get_db ()as conn :
    st =conn .execute ("SELECT status FROM gift_requests WHERE id=?",(bad_gift ,)).fetchone ()['status']
    coins_a =conn .execute ("SELECT coins FROM users WHERE username='Ana134'").fetchone ()['coins']
check (r .status_code >=400 and st !='accepted'and coins_a >=coins_b ,
f'aceite fora do catalogo recusa/estorna ({r .status_code }/{st }) (500#250)')

# 500#223/#224: lockout senha de clube por IP+alvo
with get_db ()as conn :
    cur =conn .execute ("INSERT INTO clubs (name, leader, privacy, password_hash, member_count) VALUES ('Trancado134','Ana134','private_password',?,1)",
    (__import__ ('werkzeug.security',fromlist =['generate_password_hash']).generate_password_hash ('segredo-clube',method ='scrypt'),))
    locked_id =cur .lastrowid 
club_join_failures ._requests .clear ();limiter ._requests .clear ()
codes =[]
for _ in range (10 ):
    codes .append (bia .post ('/clubs/join',json ={'club_id':locked_id ,'password':'errada'}).status_code )
    limiter ._requests .clear ()
r =bia .post ('/clubs/join',json ={'club_id':locked_id ,'password':'segredo-clube'})
check (all (c ==403 for c in codes )and r .status_code ==429 and r .headers .get ('Retry-After'),
f'lockout clube apos 10 falhas ({codes [-1 ]}->{r .status_code }) (500#223/#224)')
club_join_failures ._requests .clear ();limiter ._requests .clear ()

# Novo residuo 500#36: reset/delete com Clear-Site-Data
duda =reg ('Duda134');limiter ._requests .clear ()
r =duda .post ('/account/reset',json ={'confirmation':'RESET_ACCOUNT'})
check (r .status_code ==200 and 'storage'in (r .headers .get ('Clear-Site-Data')or ''),
f'reset com Clear-Site-Data ({r .status_code })')
edu =reg ('Edu134');limiter ._requests .clear ()
r =edu .post ('/account/delete',json ={'confirmation':'Edu134'})
check (r .status_code ==200 and 'storage'in (r .headers .get ('Clear-Site-Data')or ''),
f'delete com Clear-Site-Data ({r .status_code })')

# 500#143/#192: state de estranho 403 sem describe_ratings
import blueprints .game as game_mod 
with get_db ()as conn :
    cur =conn .execute ("INSERT INTO games (id, game_type, status, white_user, black_user, creator_user, fen, history, turn) "
    "VALUES ('state134','pvp','active','Ana134','Bia134','Ana134',?, '[]', 'w')",
    ('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1',))
_calls =[0 ];_orig =game_mod .describe_ratings 
def _counting (*a ,**k ):
    _calls [0 ]+=1 ;return _orig (*a ,**k )
game_mod .describe_ratings =_counting 
try :
    limiter ._requests .clear ()
    # Beta 159 (500#142): espectador livre — estranho logado assiste;
    # anonimo segue 403 sem disparar describe_ratings.
    r =app .test_client ().get ('/game/state134/state')
    check (r .status_code ==404 and _calls [0 ]==0 ,
    f'state anonimo 404 sem ratings ({r .status_code }, {_calls [0 ]} chamadas) (500#143/#192)')
    r =caio .get ('/game/state134/state')
    check (r .status_code ==200 
    and r .get_json ().get ('player_color')=='spectator',
    f'state estranho logado e espectador livre ({r .status_code }) (Beta 159)')
    r =ana .get ('/game/state134/state')
    check (r .status_code ==200 and _calls [0 ]>=1 ,f'state participante 200 ({r .status_code })')
finally :
    game_mod .describe_ratings =_orig 
    with get_db ()as conn :
        conn .execute ("UPDATE games SET status='aborted' WHERE id='state134'")

        # 500#162: poll da fila refresca rating/faixa preservando queued_at
with get_db ()as conn :
    conn .execute ("UPDATE users SET rating=1100 WHERE username='Ana134'")
    conn .execute ("INSERT OR REPLACE INTO ranked_queue (username, rating, min_rating, max_rating, time_control, status, queued_at, heartbeat_at) "
    "VALUES ('Ana134', 1000, 900, 1200, '180,2', 'waiting', datetime('now','-30 seconds'), CURRENT_TIMESTAMP)")
    queued_at0 =conn .execute ("SELECT queued_at FROM ranked_queue WHERE username='Ana134'").fetchone ()['queued_at']
limiter ._requests .clear ()
r =ana .get ('/matchmaking/ranked/status')
with get_db ()as conn :
    q =conn .execute ("SELECT rating, min_rating, max_rating, queued_at FROM ranked_queue WHERE username='Ana134'").fetchone ()
check (q and (q ['rating'],q ['min_rating'],q ['max_rating'])==(1100 ,1000 ,1300 )
and q ['queued_at']==queued_at0 ,
f'fila refresca rating/faixa ({tuple (q )if q else None }) (500#162)')
with get_db ()as conn :
    conn .execute ("DELETE FROM ranked_queue WHERE username='Ana134'")

    # 500#167: mission_awards dedupe + indice parcial + NULL intacto
with get_db ()as conn :
    conn .execute ("DROP INDEX IF EXISTS idx_mission_awards_game_unique")
    for _ in range (3 ):
        conn .execute ("INSERT INTO mission_awards (username, mission_id, game_id) VALUES ('Ana134', 5, 'jogo134')")
    for _ in range (2 ):
        conn .execute ("INSERT INTO mission_awards (username, mission_id, game_id) VALUES ('Ana134', 6, NULL)")
init_db ()
with get_db ()as conn :
    n_game =conn .execute ("SELECT COUNT(*) n FROM mission_awards WHERE username='Ana134' AND mission_id=5").fetchone ()['n']
    n_null =conn .execute ("SELECT COUNT(*) n FROM mission_awards WHERE username='Ana134' AND mission_id=6").fetchone ()['n']
    conn .execute ("INSERT OR IGNORE INTO mission_awards (username, mission_id, game_id) VALUES ('Ana134', 5, 'jogo134')")
    n_after =conn .execute ("SELECT COUNT(*) n FROM mission_awards WHERE username='Ana134' AND mission_id=5").fetchone ()['n']
check (n_game ==1 and n_null ==2 and n_after ==1 ,
f'mission_awards unico por jogo, NULL livre ({n_game }/{n_null }/{n_after }) (500#167)')

# 500#138: missoes de bot sem game_id nao progridem
with get_db ()as conn :
    res =game_mod .update_bot_missions_for_result (conn ,'bot','Ana134','Bot:1',500 ,180 ,2 ,'white','checkmate',[])
check (res ==[],'update_bot_missions sem game_id fail-closed (500#138)')

# 500#172: limite de criacao antes do motor
with get_db ()as conn :
    for i in range (3 ):
        conn .execute ("INSERT INTO games (id, game_type, status, white_user, black_user, creator_user, fen, history, turn) "
        "VALUES (?, 'bot', 'active', 'Caio134', 'Bot', 'Caio134', ?, '[]', 'w')",
        (f'limite134-{i }','rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'))
_motor =[0 ];_orig_motor =game_mod ._bot_move_strict 
game_mod ._bot_move_strict =lambda *a ,**k :(_motor .__setitem__ (0 ,_motor [0 ]+1 ),_orig_motor (*a ,**k ))[1 ]
try :
    limiter ._requests .clear ()
    r =caio .post ('/game/create',json ={'mode':'bot','color':'black','time_control':'180,2','bot_number':1 })
    check (r .status_code ==409 and _motor [0 ]==0 ,
    f'criacao no limite 409 sem motor ({r .status_code }, {_motor [0 ]}) (500#172)')
    limiter ._requests .clear ()
    r =caio .post ('/game/restore',json ={'history':[],'bot_number':1 ,'time_control':'180,2','color':'black'})
    check (r .status_code in (400 ,409 )and _motor [0 ]==0 ,
    f'restore com ativa sem motor ({r .status_code }, {_motor [0 ]}) (500#173)')
finally :
    game_mod ._bot_move_strict =_orig_motor 
    with get_db ()as conn :
        conn .execute ("UPDATE games SET status='aborted' WHERE id LIKE 'limite134-%'")

        # 500#27: reuso do predecessor em graca nao estende a validade
from core .auth_sessions import issue_remember_token ,rotate_remember_token ,authenticate_remember_token ,_hash 
_tok =issue_remember_token ('Ana134')
rotate_remember_token (_tok )
with get_db ()as conn :
    _exp1 =conn .execute ("SELECT expires_at FROM auth_sessions WHERE token_hash=?",(_hash (_tok ),)).fetchone ()['expires_at']
check (authenticate_remember_token (_tok )=='Ana134','predecessor em graca autentica (500#27)')
rotate_remember_token (_tok )
with get_db ()as conn :
    _exp2 =conn .execute ("SELECT expires_at FROM auth_sessions WHERE token_hash=?",(_hash (_tok ),)).fetchone ()['expires_at']
check (_exp2 ==_exp1 ,f'reuso nao estende validade ({_exp1 } -> {_exp2 }) (500#27)')

print ()
if errors :
    print (f'{len (errors )} FALHA(S)');sys .exit (1 )
print ('Beta 134: todos os checks passaram.')
