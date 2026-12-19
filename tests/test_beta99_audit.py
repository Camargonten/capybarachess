"""Beta 99 (meta final): revisão geral backend + frontend.

Correções provadas aqui: blocklist de senha comum (500#2), método de
hash pinado (500#3), headers/CSP/cache (500#48/49/50/52), text_field
nos campos de busca restantes (classe da Beta 98) e textos do banner
de fim de partida traduzidos nos 7 idiomas.

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta100.db python3 tests/test_beta100_audit.py
"""
import os ,sys 
sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .dirname (os .path .abspath (__file__ )))
import xadrez 
from _csrf_client import install as _install 
from core .security import PASSWORD_HASH_METHOD ,limiter ,password_meets_policy 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

app =_install (xadrez .app );errors =[];PASSWORD ='Capy!9876'
def check (c ,l ):
    print (('ok   'if c else 'FALHA'),l )
    if not c :errors .append (l )
def root ():
    return os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
def read (*p ):
    return open (os .path .join (root (),*p ),encoding ='utf-8').read ()

    # Blocklist: núcleo comum recusado mesmo com símbolo; senha boa passa.
for weak in ('Senha123!','password1!','Qwerty123!','abc123!','Flamengo1!'):
    check (not password_meets_policy (weak ),f'senha comum recusada: {weak }')
check (password_meets_policy (PASSWORD ),'senha forte aceita')

# Hash pinado: constante única e nenhum generate sem method=.
check (PASSWORD_HASH_METHOD =='scrypt','metodo de hash pinado scrypt')
for path in (('blueprints','auth.py'),('blueprints','social.py'),
('core','db.py'),('xadrez.py',)):
    src =read (*path )
    calls =[ln for ln in src .splitlines ()if 'generate_password_hash('in ln 
    or '_hash_password('in ln ]
    check (all ('method=PASSWORD_HASH_METHOD'in ln or 'import'in ln 
    for ln in calls ),f'hash pinado em {"/".join (path )}')

    # Headers: CORP, Permissions ampliada, CSP fechada, cache por versão.
limiter ._requests .clear ()
r =app .test_client ().get ('/')
check (r .headers .get ('Cross-Origin-Resource-Policy')=='same-origin','CORP same-origin')
check ('payment=()'in r .headers .get ('Permissions-Policy',''),'Permissions-Policy ampliada')
csp =r .headers .get ('Content-Security-Policy','')
check ("manifest-src 'self'"in csp and "frame-src 'none'"in csp ,'CSP manifest/frame fechados')
limiter ._requests .clear ()
r =app .test_client ().get ('/static/capybara-beta.css')
check ('immutable'not in r .headers .get ('Cache-Control',''),'asset sem ?v= nao e immutable')
limiter ._requests .clear ()
r =app .test_client ().get (f'/static/capybara-beta.css?v={ASSET_V}')
check ('immutable'in r .headers .get ('Cache-Control',''),'asset com ?v= e immutable')

# Cadastro com senha comum recusado; conta boa entra e hash é scrypt.
limiter ._requests .clear ()
r =app .test_client ().post ('/register',json ={'username':'fraco99','password':'Senha123!'})
check (r .status_code ==400 ,'cadastro senha comum 400')
limiter ._requests .clear ()
c =app .test_client ()
r =c .post ('/register',json ={'username':'alice99','password':PASSWORD })
check (r .status_code ==200 ,'cadastro senha forte 200')
from core .db import get_db 
with get_db ()as conn :
    stored =conn .execute ("SELECT password FROM users WHERE username='alice99'").fetchone ()[0 ]
check (str (stored ).startswith ('scrypt:'),'hash gravado scrypt')

# text_field: nenhum str(data.get( restante nos blueprints.
for name in ('game.py','social.py','user.py','auth.py'):
    check ('str(data.get('not in read ('blueprints',name ),f'sem str(data.get em {name }')

    # Frontend: banner localizado e chaves novas nos 6 idiomas.
html =read ('templates','index.html','index.html')
html =__import__ ('i18n_fonte').com_dicionarios (html )# Beta 293 (item 6)
check ("localizeStaticPhrase(reason ||"in html ,'banner motivo localizado')
check ("translateFeaturePhrase('{n} missão(ões) concluída(s)!'"in html ,'missoes banner traduzidas')
for key in ("'Vitória!'","'{n} missão(ões) concluída(s)!'","'Copie abaixo:'"):
    check (html .count (key )>=6 ,f'chave {key } nos 6 idiomas')
check ('respondClubInvite(${safeId(i.id)}'in html ,'convite com safeId')
check ('rankedJoinInFlight'in html ,'trava join fila ranqueada')
check ('setupSeq !== gameEntrySeq'in html ,'rAF setup com sequencia')
check ('function safeDecode'in html ,'safeDecode presente')
css =read ('static','capybara-beta.css')
check ('max-height: 46dvh'in css ,'barra pos-jogo limitada no mobile')

# Avatar JPEG: EXIF apos lixo/EOI nao vaza (auditoria Beta 99).
from blueprints .user import _strip_jpeg_exif 
_sof =b'\xff\xc0\x00\x11\x08\x00\x10\x00\x10\x03\x01\x22\x00\x02\x11\x01\x03\x11\x01'
_exif =b'\xff\xe1\x00\x10Exif\x00\x00GPSDATA!'
check (b'GPS'not in _strip_jpeg_exif (b'\xff\xd8'+_sof +b'LIXO'+_exif ),'EXIF apos lixo removido')
check (b'GPS'not in _strip_jpeg_exif (b'\xff\xd8'+_sof +b'\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00\xfb\xff\xd9'+_exif ),'EXIF apos EOI removido')

# Versão beta100 em todo lugar.
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta100')
check (f'?v={ASSET_V}'in html ,'assets beta100')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'SW v99')


# --- Auditorias de backend entregues apos a primeira leva (Beta 99) ---
# Livro ausente/corrompido nao derruba a analise.
import chess as _chess 
from core import opening_book as _ob 
_saved =_ob ._positions 
_ob ._positions =None 
try :
    _orig_load =_ob ._load 
    _ob ._load =lambda :None 
    check (_ob .book_info (_chess .Board ())is None ,'livro ausente devolve None sem TypeError')
finally :
    _ob ._load =_orig_load 
    _ob ._positions =_saved 

    # google_sub vazio nao conta como vinculado; presenca futura nao e online.
from core .security import google_account_is_linked 
from blueprints .social import is_user_online 
with get_db ()as conn :
    conn .execute ("UPDATE users SET google_sub = '' WHERE username = 'alice99'")
    check (not google_account_is_linked (conn ,'alice99'),"google_sub='' nao vinculado")
    conn .execute ("INSERT OR REPLACE INTO user_presence (username, last_seen_at) VALUES ('alice99', datetime('now', '+1 day'))")
    check (not is_user_online (conn ,'alice99'),'presenca futura nao online')

    # Conta gemea com caixa acentuada recusada.
limiter ._requests .clear ()
r =app .test_client ().post ('/register',json ={'username':'josé99','password':PASSWORD })
check (r .status_code ==200 ,'cadastro josé99 200')
limiter ._requests .clear ()
r =app .test_client ().post ('/register',json ={'username':'JOSÉ99','password':PASSWORD })
check (r .status_code ==409 ,'gemea JOSÉ99 recusada 409')

# Visitante sem sessao nao e participante de desafio waiting (lado NULL).
with get_db ()as conn :
    conn .execute ("INSERT INTO games (id, white_user, black_user, creator_user, game_type, status, fen, history, turn) VALUES ('wait99', NULL, NULL, 'alice99', 'pvp', 'waiting', ?, '[]', 'w')",
    (_chess .Board ().fen (),))
limiter ._requests .clear ()
r =app .test_client ().get ('/game/wait99/state')
check (r .status_code ==404 ,'state waiting sem sessao 404 (Beta 159 anti-oraculo)')

# Surrogate em chat da partida e presente nao vira 500.
limiter ._requests .clear ()
r =c .post ('/game/wait99/chat',json ={'message':'oi \ud800'})
check (r .status_code !=500 ,'chat surrogate sem 500')
limiter ._requests .clear ()
r =c .post ('/gifts/send',json ={'recipient':'josé99','item_id':'frame_oak','message':'oi \ud800'})
check (r .status_code !=500 ,'presente surrogate sem 500')

# Missao com claimed NULL volta a ser resgatavel.
with get_db ()as conn :
    conn .execute ("INSERT OR REPLACE INTO missions (username, mission_id, progress, completed, claimed) VALUES ('alice99', 41, 1, 1, NULL)")
limiter ._requests .clear ()
r =c .post ('/missions/claim',json ={'mission_id':41 })
check (r .status_code ==200 ,'missao claimed NULL resgata')

# Estruturais das correcoes de auditoria.
game_src =read ('blueprints','game.py')
check ('bool(current_user) and current_user in (white_user, black_user)'in game_src ,'state participante exige sessao')
check ('earned_coins = award_pvp_coins'in game_src ,'claim_timeout devolve earned_coins PvP')
check ('Dica indisponível nesta posição'in game_src ,'bot_move anti-oraculo por posicao')
check ('"game.game_claim_draw"'in read ('xadrez.py'),'claim_draw publico p/ convidado')
social_src =read ('blueprints','social.py')
check ("row['show_seal']"in social_src ,'ranking respeita show_seal')
check ('role if role in CLUB_ROLE_RANK'in social_src ,'cargo corrompido fail-closed')

print ('ERROS:',errors if errors else 'nenhum')
sys .exit (1 if errors else 0 )
