"""Beta 96: auditoria de seguranca + MELHORIAS_500 (itens implementados).

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta96.db python3 tests/test_beta96_audit.py
"""
import os ,sys ,time ,json 
sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .dirname (os .path .abspath (__file__ )))
import xadrez 
from _csrf_client import install as _install 
from core .db import get_db 
from core .security import limiter 
from core .sanitize import as_text ,safe_int ,text_field 
from core .engine import blunder_chance ,categorize_time_control ,elo_expected 
from core .db_postgres import normalize_dsn 
from blueprints .user import _strip_jpeg_exif ,_strip_png_metadata 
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
def reg (name ):
    limiter ._requests .clear ();c =app .test_client ()
    r =c .post ('/register',json ={'username':name ,'password':PASSWORD });assert r .status_code ==200 ,(r .status_code ,r .get_json ())
    limiter ._requests .clear ();return c 

    # helpers
check (as_text (memoryview (b'abc'))=='abc'and as_text (bytearray (b'x'))=='x','as_text memoryview/bytearray')
check (safe_int ('1_000',7 )==7 and safe_int (b'5',7 )==5 ,'safe_int underscore/bytes')
check ('\ud800'not in text_field ('a\ud800b'),'text_field surrogate removido')
check (0 <blunder_chance ('x')<=1 and blunder_chance (None )>0 and blunder_chance (float ('nan'))>0 ,'blunder_chance saneado')
check (categorize_time_control (True ,0 )=='bullet'and categorize_time_control (-999 ,0 )=='bullet','categorize bool/negativo')
check (abs (elo_expected (True ,400 )-0.5 )<1e-9 ,'elo_expected bool neutro')
check ('sslmode=require'in normalize_dsn ('postgres://u:p@host/db?sslmode=disable'),'DSN remoto forca TLS')
check ('sslmode=require'in normalize_dsn ('postgres://u:p@localhost/db?host=remoto.example'),'DSN ?host remoto forca TLS')
check ('sslmode'not in normalize_dsn ('postgres://u:p@localhost/db'),'DSN local sem TLS forcado')

# avatar whitelist
jpeg =b'\xff\xd8\xff\xe0\x00\x10JFIF\x00'+b'\x00'*9 +b'\xff\xfe\x00\x08segredo'+b'\xff\xda\x00\x08'+b'\x00'*6 +b'\xff\xd9'
check (b'segredo'not in _strip_jpeg_exif (jpeg )and b'JFIF'not in _strip_jpeg_exif (jpeg ),'JPEG sem COM/APPn')
def chunk (t ,d =b''):
    import zlib ,struct 
    return struct .pack ('>I',len (d ))+t +d +struct .pack ('>I',zlib .crc32 (t +d )&0xffffffff )
png =b'\x89PNG\r\n\x1a\n'+chunk (b'IHDR',b'\x00'*13 )+chunk (b'iCCP',b'segredo')+chunk (b'IDAT',b'x')+chunk (b'IEND')
check (b'segredo'not in _strip_png_metadata (png ),'PNG whitelist chunks')

alice =reg ('alice96');bob =reg ('bob96')
# JSON nao-objeto social/user nao 500
for path in ['/friends/request','/profile/bio','/clubs/1/follow','/promo/redeem']:
    limiter ._requests .clear ();r =alice .post (path ,json =[1 ,2 ])
    check (r .status_code !=500 ,f'JSON lista {path } nao 500 ({r .status_code })')
    # follow sem campo nao desfaz / 400
with get_db ()as conn :
    conn .execute ("INSERT INTO clubs (name,leader,privacy) VALUES ('Clube96','alice96','public')")
    cid =conn .execute ("SELECT id FROM clubs WHERE name='Clube96'").fetchone ()['id']
    conn .execute ("INSERT OR IGNORE INTO club_follows (club_id,username) VALUES (?,?)",(cid ,'bob96'))
limiter ._requests .clear ();r =bob .post (f'/clubs/{cid }/follow',json ={})
check (r .status_code ==400 ,'follow sem campo 400')
with get_db ()as conn :
    n =conn .execute ("SELECT COUNT(*) n FROM club_follows WHERE club_id=? AND username='bob96'",(cid ,)).fetchone ()['n']
check (n ==1 ,'follow preservado sem campo')

# analise com selo em jogo bloqueada; treino sem selo livre (mock motor)
import core .analysis as am ;orig =am .analyze_position 
am .analyze_position =lambda board ,seconds =0.6 :{'cp':0 ,'mate':None ,'win_white':50.0 ,'best_uci':'e2e4'}
START ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
try :
    with get_db ()as conn :
        conn .execute ("""INSERT INTO games (id,white_user,black_user,creator_user,creator_color,game_type,time_initial,time_increment,white_time,black_time,last_move_time,fen,history,turn,status,rated,classic_mode,bot_rating,bot_seal)
        VALUES ('b96-seal','alice96','Bot: GM','alice96','white','bot',180,2,180,180,?,?, '[]','w','active',0,'',2500,'GM')""",(time .time (),START ))
    limiter ._requests .clear ();r =alice .post ('/analysis/position',json ={'fen':START })
    check (r .status_code in (200 ,503 ),f'analise bot treino permitida ({r .status_code })')
    with get_db ()as conn :
        check (conn .execute ("SELECT assisted FROM games WHERE id='b96-seal'").fetchone ()['assisted']==1 ,'analise marca assisted')
finally :am .analyze_position =orig 

# empate instantaneo bot nao aceita / nao paga; takeback pvp rated 403
with get_db ()as conn :
    conn .execute ("""INSERT INTO games (id,white_user,black_user,creator_user,creator_color,game_type,time_initial,time_increment,white_time,black_time,last_move_time,fen,history,turn,status,rated,classic_mode,bot_rating,bot_seal)
    VALUES ('b96-draw','bob96','Bot: X','bob96','white','bot',180,2,180,180,?,?, '[]','w','active',0,'',500,'')""",(time .time (),START ))
    conn .execute ("""INSERT INTO games (id,white_user,black_user,creator_user,creator_color,game_type,time_initial,time_increment,white_time,black_time,last_move_time,fen,history,turn,status,rated,classic_mode)
    VALUES ('b96-tb','alice96','bob96','alice96','white','pvp',180,2,180,180,?,?,?,'b','active',1,'')""",(time .time (),START ,json .dumps ([{'uci':'e2e4','san':'e4','turn':'w'}])))
limiter ._requests .clear ();r =bob .post ('/game/b96-draw/draw_offer',json ={'action':'offer'})
check ((r .get_json ()or {}).get ('accepted')is not True ,'empate instantaneo bot nao aceito')
limiter ._requests .clear ();r =alice .post ('/game/b96-tb/takeback',json ={'action':'request'})
check (r .status_code ==403 ,f'takeback rated 403 ({r .status_code })')

# versao/estrutural
root =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
def read (*p ):return open (os .path .join (root ,*p ),encoding ='utf-8').read ()
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta96')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'SW v96')
check ('safeId('in read ('templates','index.html','index.html'),'safeId frontend')
check (os .path .exists (os .path .join (root ,'SEGURANCA.md')),'SEGURANCA.md existe')
check (read ('MELHORIAS_500.md').count ('- [')>=500 ,'MELHORIAS_500 500 itens')
if errors :print (f'\n{len (errors )} falha(s): {errors }');sys .exit (1 )
print ('\nBeta96 OK')
