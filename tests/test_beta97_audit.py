"""Beta 97: funções novas escondidas + correções das listas 300/500.

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta97.db python3 tests/test_beta97_audit.py
"""
import os ,sys ,time ,json 
sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .dirname (os .path .abspath (__file__ )))
import xadrez 
from _csrf_client import install as _install 
from core .db import get_db 
from core .security import limiter ,password_meets_policy 
from blueprints .game import award_bot_coins 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

app =_install (xadrez .app );errors =[];PASSWORD ='<redacted>'
def check (c ,l ):
    print (('ok   'if c else 'FALHA'),l )
    if not c :errors .append (l )
def reg (name ):
    limiter ._requests .clear ();c =app .test_client ()
    r =c .post ('/register',json ={'username':name ,'password':PASSWORD });assert r .status_code ==200 ,(r .status_code ,r .get_json ())
    limiter ._requests .clear ();return c 

    # Política de senha: só símbolos não passa; letra/dígito + símbolo passa (500#1)
check (not password_meets_policy ('!!!!!!!'),'senha só símbolos recusada')
check (password_meets_policy ('abc123!x'),'senha letra+digito+simbolo aceita')# Beta 99: abc123 puro entrou na blocklist
check (not password_meets_policy ('abcdefg'),'senha sem simbolo recusada')

alice =reg ('alice97');bob =reg ('bob97')
# Senha igual ao nick recusada; troca pela mesma recusada (500#2)
limiter ._requests .clear ();r =app .test_client ().post ('/register',json ={'username':'nick97x','password':'Nick97x!'})
check (r .status_code ==400 ,'senha igual ao nick recusada')
limiter ._requests .clear ();r =alice .post ('/account/password',json ={'current_password':PASSWORD ,'new_password':PASSWORD })
check (r .status_code ==400 ,'troca pela mesma senha recusada')
# JSON não-objeto no auth não é 500
limiter ._requests .clear ();r =app .test_client ().post ('/login',json =[1 ,2 ])
check (r .status_code !=500 ,'login JSON lista nao 500')
# /auth/config sem tipo de banco (300#159)
limiter ._requests .clear ();cfg =app .test_client ().get ('/auth/config').get_json ()
check ('database'not in cfg and 'google_enabled'in cfg ,'auth/config sem banco')
# is_admin=2 não diz admin no payload (500#80)
with get_db ()as conn :
    conn .execute ("UPDATE users SET is_admin=2 WHERE username='bob97'")
limiter ._requests .clear ();me =bob .get ('/auth/me').get_json ()
check (me .get ('is_admin')is False ,'is_admin=2 nao e admin no payload')
with get_db ()as conn :
    conn .execute ("UPDATE users SET is_admin=0 WHERE username='bob97'")

    # Vitória curta contra bot não paga; 10+ meios-lances paga (500#124)
START ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
def bot_game (gid ,plies ):
# Beta 135 (500#133): historico legal de verdade (replay confere);
# repetir 'e2e4' era historico ilegal e nao paga mais.
    _moves =['e2e4','e7e5','g1f3','b8c6','f1b5','a7a6','b5a4','g8f6','e1g1','f8e7','f1e1','b7b5']
    hist =json .dumps ([{'uci':u ,'san':u ,'turn':'w'if i %2 ==0 else 'b'}for i ,u in enumerate (_moves [:plies ])])
    with get_db ()as conn :
        conn .execute ("""INSERT INTO games (id,white_user,black_user,creator_user,creator_color,game_type,time_initial,time_increment,white_time,black_time,last_move_time,fen,history,turn,status,rated,classic_mode,bot_rating)
        VALUES (?,'alice97','Bot: X','alice97','white','bot',180,2,180,180,?,?,?,'b','finished',0,'',500)""",(gid ,time .time (),'r1bqk2r/2ppbppp/p1n2n2/1p2p3/B3P3/5N2/PPPP1PPP/RNBQR1K1 w kq - 2 7'if plies >=12 else START ,hist ))
bot_game ('b97-curta',4 );bot_game ('b97-longa',12 )
with get_db ()as conn :
    check (award_bot_coins (conn ,'b97-curta','alice97','white',True ,180 ,2 )==0 ,'vitoria curta bot nao paga')
    check (award_bot_coins (conn ,'b97-longa','alice97','white',True ,180 ,2 )>0 ,'vitoria longa bot paga')

    # Clube: settings não aumenta vagas grátis (500#278); senha longa recusada (500#280)
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins=5000 WHERE username='alice97'")
limiter ._requests .clear ();r =alice .post ('/clubs/create',json ={'name':'Clube97','privacy':'public'})
check (r .status_code ==200 ,f'cria clube ({r .status_code })')
cid =r .get_json ()['club_id']
limiter ._requests .clear ();r =alice .post (f'/clubs/{cid }/settings',json ={'max_members':5000 })
check (r .status_code ==400 ,'settings nao aumenta vagas gratis')
limiter ._requests .clear ();r =alice .post (f'/clubs/{cid }/settings',json ={'max_members':50 })
check (r .status_code ==200 ,'settings mantem teto atual')
limiter ._requests .clear ();r =alice .post ('/clubs/create',json ={'name':'Clube97b','privacy':'private_password','password':'x'*129 })
check (r .status_code ==400 ,'senha de clube >128 recusada')
# Check-in: sair e voltar não farma XP no mesmo dia (500#297)
limiter ._requests .clear ();r =alice .post (f'/clubs/{cid }/checkin',json ={})
check (r .status_code ==200 ,'checkin ok')
with get_db ()as conn :
    xp1 =conn .execute ("SELECT xp FROM clubs WHERE id=?",(cid ,)).fetchone ()['xp']
    conn .execute ("DELETE FROM club_members WHERE club_id=? AND username='alice97'",(cid ,))
    conn .execute ("INSERT INTO club_members (club_id,username,role) VALUES (?,'alice97','leader')",(cid ,))
limiter ._requests .clear ();r =alice .post (f'/clubs/{cid }/checkin',json ={})
check (r .status_code ==409 ,'checkin sair/voltar nao farma')
with get_db ()as conn :
    xp2 =conn .execute ("SELECT xp FROM clubs WHERE id=?",(cid ,)).fetchone ()['xp']
check (xp1 ==xp2 ,'xp checkin nao duplicou')

# Promo admin: resposta genérica, sem oráculo (500#226)
limiter ._requests .clear ();r =bob .post ('/redeem_promo',json ={'code':'adm'})
body =str (r .get_json ())
check (r .status_code ==400 and 'Administrador'not in body ,'promo admin sem oraculo')

# Presença futura não é online (300#62)
with get_db ()as conn :
    conn .execute ("INSERT OR REPLACE INTO user_presence (username,last_seen_at) VALUES ('bob97', datetime('now','+1 day'))")
limiter ._requests .clear ();rows =alice .get ('/ranking/online').get_json ()['ranking']
bob_row =[x for x in rows if x ['username']=='bob97']
check (bob_row and bob_row [0 ]['online']is False ,'presenca futura nao online')

# Estrutural: funções novas + traduções + versão
root =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
def read (*p ):return open (os .path .join (root ,*p ),encoding ='utf-8').read ()
html =read ('templates','index.html','index.html')
html =__import__ ('i18n_fonte').com_dicionarios (html )# Beta 293
for token in ['btn-download-pgn','btn-copy-fen','btn-copy-my-nick','btn-reset-local-prefs',
'function downloadPGN','function copyFinalFen','function copyMyNick',
'function resetLocalPreferences','Atalhos de teclado']:
    check (token in html ,f'funcao nova {token }')
for phrase in ['Baixar PGN','Copiar FEN final','Copiar meu nick']:
    check (html .count (phrase )>=7 ,f'traducao 7 idiomas: {phrase }')
check ("cleanParams.delete('google_error')"in html ,'google_error preserva join')
check ('dailyOverrideId'in read ('static','capybara-studies.js'),'puzzle do dia sem apagar continuar')
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta100')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'SW v97')
check (f'?v={ASSET_V}'in html ,'assets beta100')
if errors :print (f'\n{len (errors )} falha(s): {errors }');sys .exit (1 )
print ('\nBeta97 OK')
