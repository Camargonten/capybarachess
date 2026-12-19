"""Beta 136: auth/seguranca, jogo/core, social/frontend.

Fecha 500#32/39/41/42/58/60/86/160/164/190/193/195/196/197/203/
226/243/261/267/272/318/323/336/337/338/367/368/392/417/419/423/
461/467/468/487; 300#43/47/49/57/133/140/157/174/230/263/299.
Parciais: 500#28 (log reuso), #40 (ALLOWED_HOSTS opcional),
#76 (trilha sem PII), #141 (purga waiting), #211 (pragmas),
#402/#404 (migrate dry-run/confirmacao); 300#121 (PNG CRC/zlib).
Novos: logout nao revoga remember de outra conta; google_sub
corrompido nao bloqueia vinculo; dummy na troca/reset/delete.

Rode contra banco descartavel:
    DATABASE_PATH=/tmp/beta136.db python3 tests/test_beta136_audit.py
"""
import os ,sys ,re ,struct ,zlib ,binascii 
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
cfg =read ('core','config.py');sw =read ('static','sw.js')
# 300#299/#174: consistencia de versao APP_VERSION x SW x assets x changelog
check (f"'{APP_VERSION}'"in cfg ,'APP_VERSION beta.204')
check (f'capybara-beta-shell-{SW_V}'in sw and f'?v={ASSET_V}'in sw and f'?v={ASSET_V}'in tpl ,
'SW/assets beta137 (300#299/174)')
check (read ('BETA_CHANGELOG.md').startswith (f'# Capybara Chess Beta {APP_VERSION}'),
'changelog beta137 (300#299)')
check ('body.beta-focus #connection-toast'in tpl ,'regra CSS do Gabriel preservada')
# auth/seguranca estrutural
xz =read ('xadrez.py');sec =read ('core','security.py');auth =read ('blueprints','auth.py')
check ('if TRUST_PROXY:'in xz and 'TRUST_PROXY'in cfg ,'ProxyFix condicional (500#39/41)')
check ('ALLOWED_HOSTS'in xz and 'ALLOWED_HOSTS'in cfg ,'allowlist Host opcional (500#40 parcial)')
check ('SECRET_KEY_FALLBACKS'in cfg and 'SECRET_KEY_FALLBACKS=SECRET_KEY_FALLBACKS'in xz ,
'rotacao SECRET_KEY (500#86)')
check ('"csrf_token": get_csrf_token()'not in auth ,'csrf fora dos JSON (500#42)')
check ('<link rel="preconnect"'not in tpl ,'sem preconnect CDN (500#58)')
check ("worker-src 'self';"in sec and "worker-src 'self' blob:"not in sec ,'worker-src sem blob (500#60)')
check ('google_sub_sane(current_google_sub)'in xz ,'google_sub corrompido nao bloqueia vinculo')
check ('expected_username='in xz and 'expected_username='in auth ,
'logout revoga so token da propria conta')
check ('promo_failures'in sec and 'promo_failures.record'in read ('blueprints','user.py'),
'lockout promo (500#226)')
check ("record_security_event('login_failed'"in auth and "record_security_event('password_changed'"in auth ,
'trilha auditoria persistente sem PII (500#76, Beta 150)')
check ('robots_txt'in xz and 'Disallow: /auth/'in xz ,'robots.txt (500#417)')
check ('--threads 32'in read ('DEPLOY.md')and 'SECRET_KEY_FALLBACKS'in read ('DEPLOY.md'),  # Mescla Beta 344: DEPLOY da 343 (32 threads, igual Procfile/Dockerfile)
'DEPLOY atualizado (500#419/86)')
check ('--dry-run'in read ('tools','migrate_sqlite_to_postgres.py'),
'migrate dry-run/confirmacao (500#402 parcial)')
check ('predecessor reusado'in read ('core','auth_sessions.py'),'log reuso predecessor (500#28 parcial)')
# jogo/core
game =read ('blueprints','game.py');db =read ('core','db.py')
check ('_bot_move_signature_cache[fn]'in game and "'remaining_time' in params"in game ,
'bot_move_strict kwargs/cache (300#47)')
check ('board.is_legal(bot_obj)'in game ,'is_legal (500#193)')
check ('attach_rating_summary falhou'in game ,'log rating summary (300#49)')
check ('_heartbeat_started'in db ,'heartbeat singleton (300#57)')
check ('games_status_fen_prefix_idx'in db and 'substr(CAST(fen AS TEXT), 1, 32)'in game ,
'indice anti-oraculo (500#197)')
check ('ranked_queue_cast_idx'in db ,'indice fila (500#196)')
check ('_wal_checked_paths'in db and 'cache_size = -8000'in db ,'WAL 1x + pragmas (500#203/211 parcial)')
check ("termination_reason = 'Desafio expirado.'"in db ,'purga waiting vencido (500#141 parcial)')
check ('"kind": "bot"'in read ('core','rating.py'),'kind bot (500#190)')
check ('CALIB2_FACTOR_START'in read ('core','rating.py'),'constantes calib2 (300#43)')
check ('commit() apos close()'in read ('core','db_postgres.py'),'PG commit pos-close loga (500#392)')
check ('reset_engine_options'in read ('core','engine.py')and 'Clear Hash'in read ('core','engine.py'),
'reset motor UCI_Elo/Clear Hash (500#356/361)')
check ('_EXPECTED_SHA256'in read ('core','opening_book.py'),'checksum livro (500#370)')
check ("'seconds': round(evaluation['seconds']"in read ('core','analysis.py'),
'seconds por posicao (500#372)')
# social/frontend
user =read ('blueprints','user.py');social =read ('blueprints','social.py')
check ("methods=['GET']"in user .split ('/studies/progress')[1 ][:80 ]or 
"route('/studies/progress', methods=['GET'])"in user ,'GET estudos (500#336)')
check ('pullStudyProgress'in read ('static','capybara-studies.js'),'cliente busca progresso (500#336)')
check ("' '.join(unicodedata.normalize('NFC', mapped).split())"in sec ,
'esqueleto colapsa espacos (500#267)')
check ('bio não pode conter links'in user ,'bio sem link (500#323)')
check ("datetime('now', '-{PRESENCE_PING_MIN_INTERVAL_SECONDS} seconds')"in social # Beta 169: constante
and 'PRESENCE_PING_MIN_INTERVAL_SECONDS = 30'in social ,
'presence ping condicional (500#243)')
check ('cancelClubWar'in tpl and "ct('decline')"not in tpl .split ('is_challenger')[1 ][:400 ],
'cancelar guerra com confirmacao (500#318)')
check ('game-screen'in tpl .split ('function pollGameChat')[1 ][:500 ],'poll chat so na partida (500#461)')
check ('uiToastKind(message)'in tpl ,'toast kind original (300#263)')
check ('leaveRankedQueue(true)'in tpl ,'aviso sair da fila (500#487)')
for lang in ('en','es','fr','ru','de','hi'):
    check (lang in tpl .split ('const featurePhrases = {')[1 ][:20000 ],f'beta136Phrases {lang }')

    # --- funcional (banco descartavel) ---
os .environ .setdefault ('DATABASE_PATH','/tmp/beta136.db')
from xadrez import create_app 
sys .path .insert (0 ,os .path .join (ROOT ,'tests'))
from _csrf_client import install as _install_csrf 
app =_install_csrf (create_app ());app .config ['TESTING']=True 
a =app .test_client ();b =app .test_client ()
check (a .post ('/register',json ={'username':'beta136alice','password':'senha-forte-136'}).status_code in (200 ,201 ),'register alice')
check (b .post ('/register',json ={'username':'beta136bob','password':'senha-forte-136'}).status_code in (200 ,201 ),'register bob')
me =a .get ('/auth/me').get_json ()or {}
check ('csrf_token'not in me ,'/auth/me sem csrf_token (500#42)')
cfg_r =app .test_client ().get ('/auth/config')
check ('csrf_token'not in (cfg_r .get_json ()or {}),'/auth/config sem csrf_token (500#42)')
check (app .test_client ().get ('/robots.txt').status_code ==200 ,'robots 200 (500#417)')
# logout de B com remember de A plantado nao revoga A
from core .auth_sessions import issue_remember_token ,authenticate_remember_token ,revoke_remember_token 
tok_a =issue_remember_token ('beta136alice')
b .set_cookie ('capybara_remember',tok_a )
b .post ('/logout')
check (authenticate_remember_token (tok_a )=='beta136alice',
'logout alheio nao revoga remember da vitima')
revoke_remember_token (tok_a ,expected_username ='beta136bob')
check (authenticate_remember_token (tok_a )=='beta136alice','revoke com dono errado nao apaga')
revoke_remember_token (tok_a ,expected_username ='beta136alice')
check (authenticate_remember_token (tok_a )is None ,'revoke com dono certo apaga')
# esqueleto espacos
from core .security import confusable_skeleton 
check (confusable_skeleton ('Clube  X')==confusable_skeleton ('Clube X'),'esqueleto espaco duplo (500#267)')
# bio com link recusada; sem link ok
check (a .post ('/profile/bio',json ={'bio':'visite evil.com/x'}).status_code ==400 ,'bio link 400 (500#323)')
check (a .post ('/profile/bio',json ={'bio':'jogo xadrez'}).status_code ==200 ,'bio limpa 200')
# estudos GET volta o gravado
a .post ('/studies/progress',json ={'solved_ids':[],'gambit_ids':[],'fast_ids':[]})
r =a .get ('/studies/progress')
check (r .status_code ==200 and 'solved_ids'in (r .get_json ()or {}),'GET /studies/progress 200 (500#336)')
# claim_all vazio com inventory
r =a .post ('/missions/claim_all',json ={})
check (r .status_code ==200 and 'inventory'in (r .get_json ()or {}),'claim_all schema (300#140)')
# avatar PNG: CRC/zlib (300#121 parcial)
def png_chunk (t ,data ,crc_ok =True ):
    crc =binascii .crc32 (t +data )&0xffffffff 
    if not crc_ok :crc ^=1 
    return struct .pack ('>I',len (data ))+t +data +struct .pack ('>I',crc )
ihdr =struct .pack ('>IIBBBBB',1 ,1 ,8 ,2 ,0 ,0 ,0 )
raw_ok =b'\x89PNG\r\n\x1a\n'+png_chunk (b'IHDR',ihdr )+png_chunk (b'IDAT',zlib .compress (b'\x00\x00\x00\x00'))+png_chunk (b'IEND',b'')
raw_bad_idat =b'\x89PNG\r\n\x1a\n'+png_chunk (b'IHDR',ihdr )+png_chunk (b'IDAT',b'nao-e-zlib!!!')+png_chunk (b'IEND',b'')
raw_bad_crc =b'\x89PNG\r\n\x1a\n'+png_chunk (b'IHDR',ihdr ,crc_ok =False )+png_chunk (b'IDAT',zlib .compress (b'\x00\x00\x00\x00'))+png_chunk (b'IEND',b'')
from blueprints .user import _avatar_structure_ok 
check (_avatar_structure_ok ('png',raw_ok ),'PNG valido aceito')
check (not _avatar_structure_ok ('png',raw_bad_idat ),'PNG IDAT lixo recusado (300#121)')
check (not _avatar_structure_ok ('png',raw_bad_crc ),'PNG CRC errado recusado (300#121)')
# bot_move_strict com substituto antigo (300#47)
import blueprints .game as game_mod 
import chess 
_orig =game_mod .get_bot_move_fide 
try :
    game_mod .get_bot_move_fide =lambda board ,rating :('e2e4',10 )
    check (game_mod ._bot_move_strict (chess .Board (),400 ,remaining_time =60 )[0 ]=='e2e4',
    'bot_move_strict substituto antigo (300#47)')
finally :
    game_mod .get_bot_move_fide =_orig 
    # describe_ratings kind bot (500#190) via rating.py direto se exposto
from core import rating as rating_mod 
check (hasattr (rating_mod ,'CALIB2_FACTOR_FLOOR'),'constantes calib2 expostas')
# livro checksum confere
from core .opening_book import opening_book_stats 
stats =opening_book_stats ()
check (stats .get ('loaded')and stats .get ('positions',0 )>0 ,f"livro carrega com checksum {stats }")
# promo lockout: 10 falhas -> 429 (500#226)
codes =[a .post ('/redeem_promo',json ={'code':f'chute{i }'}).status_code for i in range (11 )]
check (429 in codes ,f'promo lockout 429 {codes }')

print ('ERROS:',errors if errors else 'nenhum')
sys .exit (1 if errors else 0 )
