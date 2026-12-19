"""Beta 109 (revisão contínua 15 min): auditoria profunda — usuário/auth.

Correções provadas aqui (todas reproduzidas antes da correção na sonda
/tmp/probe109.py sobre a base Beta 108):
1. MELHORIAS_300 #120: strip do WebP removia EXIF/XMP mas mantinha as
   flags do VP8X e descartava chunk truncado em silêncio. Agora limpa
   flags ICC/EXIF/XMP, remove ICCP e truncado é imagem inválida.
2. MELHORIAS_300 #121 (parcial): avatar validava só cabeçalho — PNG sem
   IDAT e JPEG sem scan viravam avatar. Agora exige estrutura completa
   (chunks/CRC do PNG, SOF+SOS do JPEG, chunk de imagem do WebP); a
   decodificação total segue pendente (sem Pillow no deploy).
3. MELHORIAS_300 #124: purge de referências usava REPLACE substring —
   apagar "ana" mutilava "anabela". Agora só a menção inteira sai.
4. MELHORIAS_300 #125: ensure_classic_profile criava perfil/missões e
   2.133 bots para username inexistente. Sem conta, não cria nada.
5. MELHORIAS_300 #130: bio aceitava zero-width (nome já recusava).
6. MELHORIAS_300 #132: coins da resposta era calculado da leitura, não
   do gravado (compra/promo/nome/resgate). Agora relê do banco.
7. MELHORIAS_300 #134: promo unlock_all não contava no promo_count.
8. MELHORIAS_300 #135: falha ao ler temas de Estudos/gambitos cacheava
   {} para sempre sem log. Agora registra e tenta de novo na próxima.
9. MELHORIAS_300 #139: nota de missão por faixa mágica de ids e
   awarded_at em BLOB virava "b'...'". Agora pelo event_key, decodificado.
10. MELHORIAS_300 #142: matchmake comparava bot_number cru com int —
    bot excluído em BLOB voltava ao sorteio.

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta109.db python3 tests/test_beta109_audit.py
"""
import os ,sys ,struct ,base64 ,zlib ,builtins 
sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .dirname (os .path .abspath (__file__ )))
import xadrez 
from _csrf_client import install as _install 
from core .db import get_db 
from core .security import limiter 
import blueprints .user as U 
from core import constants as _constants # Beta 151: promos em core.constants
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
def read (*parts ):
    with open (os .path .join (os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))),*parts ),encoding ='utf-8')as f :
        return f .read ()
def reg (name ):
    limiter ._requests .clear ();c =app .test_client ()
    r =c .post ('/register',json ={'username':name ,'password':PASSWORD })
    assert r .status_code ==200 ,(name ,r .status_code ,r .get_json ())
    limiter ._requests .clear ();return c 
def post (c ,path ,js ):
    limiter ._requests .clear ();return c .post (path ,json =js )
def get (c ,path ):
    limiter ._requests .clear ();return c .get (path )
def sql (q ,args =()):
    with get_db ()as conn :return conn .execute (q ,args ).fetchall ()

check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'shell-{SW_V}'in read ('static','sw.js'),'SW v109')

# --- #120 WebP flags/truncado -------------------------------------------
vp8x =b'VP8X'+struct .pack ('<I',10 )+bytes ([0x2C ])+b'\x00\x00\x00'+(99 ).to_bytes (3 ,'little')+(99 ).to_bytes (3 ,'little')
exif =b'EXIF'+struct .pack ('<I',4 )+b'GPS!'
iccp =b'ICCP'+struct .pack ('<I',4 )+b'ICCP'
vp8 =b'VP8 '+struct .pack ('<I',10 )+b'\x00\x00\x00\x9d\x01\x2a'+struct .pack ('<HH',100 ,100 )
body =b'WEBP'+vp8x +exif +iccp +vp8 
webp =b'RIFF'+struct .pack ('<I',len (body ))+body 
clean =U ._strip_webp_metadata (webp )
check (clean [20 ]==0 and b'GPS!'not in clean and b'ICCP'not in clean 
and struct .unpack ('<I',clean [4 :8 ])[0 ]==len (clean )-8 ,
'#120 flags VP8X limpas, EXIF/ICCP fora, RIFF recalculado')
trunc_body =b'WEBP'+vp8 +b'VP8L'+struct .pack ('<I',500 )+b'\x2f\x00'
trunc =b'RIFF'+struct .pack ('<I',len (trunc_body ))+trunc_body 
check (U ._strip_webp_metadata (trunc )==b'','#120 chunk truncado invalida (nao descarta em silencio)')

# --- #121 estrutura do avatar -------------------------------------------
def chunk (t ,d ):
    return struct .pack ('>I',len (d ))+t +d +struct .pack ('>I',zlib .crc32 (t +d )&0xffffffff )
ihdr =chunk (b'IHDR',struct .pack ('>IIBBBBB',1 ,1 ,8 ,2 ,0 ,0 ,0 ))
png_fake =b'\x89PNG\r\n\x1a\n'+ihdr +chunk (b'IEND',b'')
idat =chunk (b'IDAT',zlib .compress (b'\x00\x00\x00\x00'))
png_ok =b'\x89PNG\r\n\x1a\n'+ihdr +idat +chunk (b'IEND',b'')
c =reg ('beta109a')
r =post (c ,'/profile/avatar',{'avatar':'data:image/png;base64,'+base64 .b64encode (png_fake ).decode ()})
check (r .status_code ==400 ,'#121 PNG sem IDAT recusado')
r =post (c ,'/profile/avatar',{'avatar':'data:image/png;base64,'+base64 .b64encode (png_ok ).decode ()})
check (r .status_code ==200 ,'#121 PNG completo aceito (controle)')
jpg_fake =b'\xff\xd8\xff\xc0'+struct .pack ('>H',11 )+b'\x08'+struct .pack ('>HH',10 ,10 )+b'\x01\x01\x11\x00'+b'\xff\xd9'
r =post (c ,'/profile/avatar',{'avatar':'data:image/jpeg;base64,'+base64 .b64encode (jpg_fake ).decode ()})
check (r .status_code ==400 ,'#121 JPEG sem scan recusado')
# Beta 228: o controle de rota usa WebP de verdade (Pillow) — o WebP
# sintetico acima segue so no teste unitario do strip (acima); pela
# rota, a decodificacao real o recusaria por pixels de lixo.
from PIL import Image as _PILImage109 
import io as _io109 
_buf109 =_io109 .BytesIO ()
_PILImage109 .new ('RGB',(1 ,1 ),(30 ,200 ,30 )).save (_buf109 ,'WEBP')
webp_real =_buf109 .getvalue ()
r =post (c ,'/profile/avatar',{'avatar':'data:image/webp;base64,'+base64 .b64encode (webp_real ).decode ()})
check (r .status_code ==200 ,'#120/#121 WebP com VP8 aceito e limpo (controle)')

# --- #124 purge so menção inteira ---------------------------------------
with get_db ()as conn :
    conn .execute ("INSERT INTO clubs (name, leader, founder, officer_notes, watchlist) VALUES ('Clube109','x','x','ana e anabela treinam','anabela, ana')")
    cid =conn .execute ("SELECT id FROM clubs WHERE name='Clube109'").fetchone ()['id']
    conn .execute ("INSERT INTO club_events (club_id, actor, kind, detail) VALUES (?, 'z','role','anabela:lider')",(cid ,))
    conn .execute ("INSERT INTO club_events (club_id, actor, kind, detail) VALUES (?, 'z','role','ana:lider')",(cid ,))
    U ._purge_club_references (conn ,'ana')
row =sql ("SELECT officer_notes, watchlist FROM clubs WHERE id=?",(cid ,))[0 ]
ev =[r ['detail']for r in sql ("SELECT detail FROM club_events WHERE club_id=? ORDER BY id",(cid ,))]
check (row ['officer_notes']==' e anabela treinam'and row ['watchlist']=='anabela, '
and ev ==['anabela:lider',':lider'],
'#124 purge remove so a mencao inteira (anabela intacta)')

# --- #125 perfil fantasma ------------------------------------------------
U .ensure_classic_profile ('fantasma109')
check (sql ("SELECT COUNT(*) n FROM classic_profiles WHERE username='fantasma109'")[0 ]['n']==0 
and sql ("SELECT COUNT(*) n FROM classic_bots WHERE username='fantasma109'")[0 ]['n']==0 ,
'#125 sem conta nao cria perfil/bots fantasma')
U .ensure_classic_profile ('beta109a')
check (sql ("SELECT COUNT(*) n FROM classic_profiles WHERE username='beta109a'")[0 ]['n']==3 ,
'#125 conta real segue com perfis (controle)')

# --- #130 bio zero-width --------------------------------------------------
r =post (c ,'/profile/bio',{'bio':'oi\u200b\u200btudo'})
check (r .status_code ==400 ,'#130 bio zero-width recusada')
r =post (c ,'/profile/bio',{'bio':'oi tudo'})
check (r .status_code ==200 ,'#130 bio normal aceita (controle)')

# --- #132/#134 promo unlock_all ------------------------------------------
_constants .PROMO_CODES ['beta109unlock']={'type':'unlock_all','set_coins':2000 }
r =post (c ,'/redeem_promo',{'code':'beta109unlock'})
row =sql ("SELECT coins, promo_count FROM users WHERE username='beta109a'")[0 ]
check (r .status_code ==200 and row ['promo_count']==1 and r .get_json ()['coins']==row ['coins'],
'#134 unlock_all conta promo_count e coins da resposta = gravado')

# --- #132 coins relido (trigger simula escrita concorrente) --------------
c2 =reg ('beta109b')
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins = 1000 WHERE username='beta109b'")
    conn .execute ("""CREATE TRIGGER beta109_bonus AFTER UPDATE OF coins ON users
                    WHEN NEW.username='beta109b' AND NEW.coins < OLD.coins
                    BEGIN UPDATE users SET coins = coins + 7 WHERE username='beta109b'; END""")
r =post (c2 ,'/purchase',{'item':'banner_pawn'})# 30 moedas (Beta 294: reajuste)
stored =sql ("SELECT coins FROM users WHERE username='beta109b'")[0 ]['coins']
check (r .status_code ==200 and stored ==977 and r .get_json ()['coins']==stored ,
'#132 coins da compra relido do banco (trigger +7 refletido)')
with get_db ()as conn :
    conn .execute ("DROP TRIGGER beta109_bonus")

    # --- #135 cache de temas ---------------------------------------------------
U ._STUDY_PUZZLE_THEMES =None 
real_open =builtins .open 
builtins .open =lambda *a ,**k :(_ for _ in ()).throw (OSError ('boom'))
try :
    failed =U ._study_puzzle_themes ()
finally :
    builtins .open =real_open 
check (failed =={}and U ._STUDY_PUZZLE_THEMES is None ,
'#135 falha de leitura nao cacheia {} para sempre')
check (len (U ._study_puzzle_themes ())>0 ,'#135 proxima chamada le o arquivo (controle)')

# --- #139 nota de missao ---------------------------------------------------
c3 =reg ('beta109c')
with get_db ()as conn :
    conn .execute ("INSERT INTO mission_awards (username, mission_id, game_id, awarded_at) VALUES ('beta109c', 97, NULL, CAST('2026-12-01 10:00' AS BLOB))")
    conn .execute ("INSERT INTO mission_awards (username, mission_id, game_id, awarded_at) VALUES ('beta109c', 41, NULL, CAST('2026-12-02 10:00' AS BLOB))")
    conn .execute ("INSERT INTO mission_awards (username, mission_id, game_id, awarded_at) VALUES ('beta109c', 81, NULL, CAST('2026-12-03 10:00' AS BLOB))")
r =get (c3 ,'/missions')
notes ={m ['id']:m ['earned_note']for m in r .get_json ()['missions']if m ['earned_note']}
check (notes .get (97 )=='Conquistada contra o tempo · 2026-12-01'
and notes .get (41 )=='Conquistada nos Estudos · 2026-12-02'
and notes .get (81 )=='Conquistada pelo rating recorde · 2026-12-03',
'#139 notas por event_key com awarded_at decodificado')

# --- #142 matchmake exclude BLOB -------------------------------------------
c4 =reg ('beta109d')
U .ensure_classic_profile ('beta109d')
with get_db ()as conn :
    conn .execute ("UPDATE classic_bots SET rating=3000 WHERE username='beta109d'")
    conn .execute ("DELETE FROM classic_bots WHERE username='beta109d' AND mode='blitz' AND bot_number IN (5,6)")
    for n in (5 ,6 ):
        conn .execute ("""INSERT INTO classic_bots (username, bot_number, mode, name_pt, name_en, name_es, name_fr, rating, style)
                        VALUES ('beta109d', CAST(? AS BLOB), 'blitz', ?, ?, ?, ?, 400, 'x')""",
        (n ,f'Bot{n }',f'Bot{n }',f'Bot{n }',f'Bot{n }'))
seen =set ()
for _ in range (10 ):
    r =post (c4 ,'/classic/matchmake',{'mode':'blitz','exclude_bot_number':5 })
    seen .add (r .get_json ()['bot']['number'])
check (seen =={6 },'#142 bot excluido em BLOB nao volta ao sorteio')

print ('FALHAS:',errors if errors else 'nenhuma')
sys .exit (1 if errors else 0 )
