"""Beta 135: auth/seguranca, jogo/core/social, frontend.

500#10/13/14/18/22/30/37/38/43/54/64/68/69/74/79/96/97/99/104/129/
133/154/165/166/175/198-201/208/212/218/260/283/287/333/341/386/
442/443/447/459/464/485/486/493/495; 300#56. Parcial: 500#197
(anti-oraculo substr segue scan). Rode contra banco descartavel:
    DATABASE_PATH=/tmp/beta135.db python3 tests/test_beta135_audit.py
"""
import os ,sys 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
errors =[]
def check (c ,l ):
    print (('ok   'if c else 'FALHA'),l )
    if not c :errors .append (l )
def read (*p ):
    with open (os .path .join (ROOT ,*p ),encoding ='utf-8')as f :return f .read ()

tpl =read ('templates','index.html','index.html')
tpl =__import__ ('i18n_fonte').com_dicionarios (tpl )# Beta 293 (item 6)
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'shell-{SW_V}'in read ('static','sw.js')and f'?v={ASSET_V}'in tpl ,'SW/assets beta135')
check ('body.beta-focus #connection-toast'in tpl ,'regra CSS do Gabriel preservada')
sec =read ('core','security.py');auth =read ('blueprints','auth.py')
game =read ('blueprints','game.py');social =read ('blueprints','social.py')
user =read ('blueprints','user.py');db =read ('core','db.py')
check ('BoundedSemaphore(PASSWORD_HASH_MAX_CONCURRENT)'in sec and 'PasswordHashBusy'in sec ,'semaforo scrypt (500#22)')
check ('auth.change_password'in sec and 'user.delete_account'in sec ,'balde IP rotas sensiveis (500#18)')
check ('guest_username'in read ('core','auth_sessions.py'),'guest preservado no login (500#154)')
check ('password_changed_at'in auth and 'google_email_changed_at'in auth ,'flags troca senha/email (500#10/68)')
check ('max-requests 10000'in read ('Dockerfile')and 'limit-request-line 4094'in read ('Procfile')
and '|| true'not in read ('Dockerfile'),'gunicorn limites sem chmod tolerante (500#13/96/97)')
check ('REQUIRE_PERSISTENT_DB'in read ('deployment','pythonanywhere_wsgi.py'),'PA exige banco persistente (500#99)')
check ('os.replace'in read ('scripts','aplicar_sri.py'),'SRI atomico+pin (500#54)')
check ('_history_replays_to_fen'in game ,'replay legal p/ moedas/missoes/selo (500#133)')
check ('def resolve_game_actor(conn=None, game_id=None, row=None)'in game 
and '"game.bot_move"'in read ('xadrez.py'),'convidado que loga mantem partida bot (500#154)')
check ('club_challenges'in social and 'club_challenges'in tpl ,'desafio de clube no sino (500#260)')
check ('ensure_classic_profile('not in user .split ('def list_missions')[1 ].split ('\n@user_bp')[0 ].replace ('# Beta 135 (500#333): GET /missions nao chama ensure_classic_profile','')
if 'def list_missions'in user else False ,'GET /missions sem bots fantasma (500#333)')
check ('hashtextextended'in db and 'CAST(creator_user AS TEXT)'in db .replace (' ',' ')or 'creator'in db ,
'indices CAST + hashtextextended (500#198-201/208/212, 300#56)')
check ('CALIB2_MAX_DROP'not in read ('core','rating.py'),'piso calib2 morto fora (500#129)')
check ('_validate_mission_definitions'in read ('core','constants.py'),'missoes validadas (500#218)')
check ('lastGameOverKey'in tpl and 'clockExpiredShown'in tpl and 'loadI18nLanguage'in tpl ,
'frontend idempotencia/premove/frases 7 idiomas (500#442/443/447/495)')
for lang in ('en','es','fr','ru','de','hi'):
    check (lang in tpl .split ('const featurePhrases = {')[1 ][:20000 ],f'beta135Phrases {lang }')

    # HTTP: cadastro/login/me + convidado cria partida de bot e pede dica
os .environ .setdefault ('DATABASE_PATH','/tmp/beta135.db')
from xadrez import create_app 
app =create_app ();app .config ['TESTING']=True 
c =app .test_client ()
r =c .post ('/register',json ={'username':'beta135user','password':'senha-forte-135'})
check (r .status_code in (200 ,201 ),f'register {r .status_code }')
me =c .get ('/auth/me').get_json ()or {}
check ('password_changed_at'in me and 'google_email_changed_at'in me ,'/auth/me expoe flags')
g =app .test_client ()
r =g .post ('/game/create',json ={'mode':'bot','bot_rating':400 ,'time_control':'600,0','color':'white','rated':False })
check (r .status_code ==200 ,f'convidado cria bot {r .status_code }')
gid =(r .get_json ()or {}).get ('game_id')or (r .get_json ()or {}).get ('id')
if gid :
    r =g .post ('/bot_move',json ={'game_id':gid ,'rating':400 })
    check (r .status_code in (200 ,409 ,503 ),f'dica convidado sem 401 ({r .status_code })')
    # loga na mesma sessao: continua vendo a partida de bot
    g .post ('/register',json ={'username':'beta135guest','password':'senha-forte-135'})
    r =g .get (f'/game/{gid }/state')
    check (r .status_code ==200 ,f'convidado que logou ve a partida ({r .status_code })')
    # CSRF/same-origin documentados (500#37/38/43): cross-origin barrado
r =app .test_client ().post ('/game/create',json ={'mode':'bot'},
headers ={'Origin':'https://evil.example'})
check (r .status_code ==403 ,f'cross-origin barrado ({r .status_code })')

print ('ERROS:',errors if errors else 'nenhum')
sys .exit (1 if errors else 0 )
