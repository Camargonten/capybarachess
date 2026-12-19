"""Beta 228 (avatar): decodificacao real + miniatura (300#121/500#232).

A validacao estrutural (Betas 72/109/136) aprovava JPEG com scan de
lixo e WebP sintetico — avatar quebrado no perfil de quem visse.
Agora a rota decodifica os pixels com Pillow (recusa quem nao
decodifica) e grava a miniatura de 512px reencodada no mesmo
formato: sem EXIF por construcao e ~100x menor nas listas sociais
e no /auth/me.

DATABASE_PATH=<descartavel> python3 tests/test_beta240_avatar.py
"""
import base64 
import io 
import os 
import struct 
import sys 

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
sys .path .insert (0 ,ROOT )
sys .path .insert (0 ,os .path .join (ROOT ,'tests'))
errors =[]


def check (cond ,label ):
    print (('ok   'if cond else 'FALHA'),label )
    if cond :
        return 
    errors .append (label )


def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as handle :
        return handle .read ()


import xadrez # noqa: E402
from _csrf_client import install as _install # noqa: E402
from core .security import limiter # noqa: E402
import blueprints .user as user_mod # noqa: E402
from PIL import Image # noqa: E402
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

app =_install (xadrez .app )
PASSWORD ='Capy!9876'


def reg (name ):
    limiter ._requests .clear ()
    client =app .test_client ()
    result =client .post ('/register',json ={'username':name ,'password':PASSWORD })
    assert result .status_code ==200 ,(name ,result .status_code ,result .get_json ())
    limiter ._requests .clear ()
    return client 


def post_avatar (client ,kind ,raw ):
    limiter ._requests .clear ()
    return client .post ('/profile/avatar',json ={
    'avatar':'data:image/%s;base64,%s'%(kind ,base64 .b64encode (raw ).decode ())})


def saved_image (result ):
    data_url =(result .get_json ()or {}).get ('avatar')or ''
    if ','not in data_url :
        return None 
    return Image .open (io .BytesIO (base64 .b64decode (data_url .split (',',1 )[1 ])))


def make_image (fmt ,size ,color =(200 ,60 ,60 )):
    buf =io .BytesIO ()
    Image .new ('RGB',size ,color ).save (buf ,fmt )
    return buf .getvalue ()


check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta253')
check (f'shell-{SW_V}'in read ('static','sw.js'),'SW v228')
check ('Pillow==13.0.0'in read ('requirements.txt'),'Pillow pinado no requirements (Beta 292: pip-audit)')
check ('Pillow==13.0.0'in read ('requirements.lock.txt'),'Pillow pinado no lock (Beta 292)')

client =reg ('beta253avatar')

# --- PNG grande: aceito, gravado como miniatura <=512 -----------------------
png_grande =make_image ('PNG',(800 ,600 ))
result =post_avatar (client ,'png',png_grande )
check (result .status_code ==200 ,'PNG 800x600 real aceito')
img =saved_image (result )
check (img is not None and img .width <=512 and img .height <=512 ,
'gravado como miniatura <=512 (veio %r)'%(img .size if img else None ,))
check (len ((result .get_json ()or {}).get ('avatar')or '')<len (png_grande ),
'data URL gravado menor que o envio')

# --- JPEG estruturalmente plausivel, scan de lixo: recusado -----------------
jpg_fake =(b'\xff\xd8'
+b'\xff\xc0'+(17 ).to_bytes (2 ,'big')+b'\x08'
+(2 ).to_bytes (2 ,'big')+(2 ).to_bytes (2 ,'big')
+b'\x03\x01\x22\x00\x02\x11\x01\x03\x11\x01'
+b'\xff\xda'+(12 ).to_bytes (2 ,'big')
+b'\x03\x01\x00\x02\x11\x03\x11\x00\x3f\x00'
+b'\x00\xff\xd9')
result =post_avatar (client ,'jpeg',jpg_fake )
check (result .status_code ==400 ,
'JPEG sintetico (scan de lixo) recusado na decodificacao')

# --- JPEG real truncado: recusado -------------------------------------------
jpg_real =make_image ('JPEG',(64 ,64 ))
result =post_avatar (client ,'jpeg',jpg_real [:len (jpg_real )//2 ])
check (result .status_code ==400 ,'JPEG truncado recusado')

# --- WebP real grande: aceito como miniatura --------------------------------
webp_grande =make_image ('WEBP',(600 ,600 ))
result =post_avatar (client ,'webp',webp_grande )
check (result .status_code ==200 ,'WebP 600x600 real aceito')
img =saved_image (result )
check (img is not None and img .width <=512 and img .height <=512 ,
'WebP gravado como miniatura <=512')

# --- JPEG com EXIF: aceito, EXIF fora por construcao -------------------------
exif_segment =b'Exif\x00\x00'+b'GPSDATA'
jpg_exif =(jpg_real [:2 ]+b'\xff\xe1'
+(len (exif_segment )+2 ).to_bytes (2 ,'big')+exif_segment 
+jpg_real [2 :])
result =post_avatar (client ,'jpeg',jpg_exif )
saved_raw =b''
if result .status_code ==200 :
    saved_raw =base64 .b64decode (result .get_json ()['avatar'].split (',',1 )[1 ])
check (result .status_code ==200 and b'GPSDATA'not in saved_raw and b'Exif'not in saved_raw ,
'JPEG com EXIF aceito sem o segmento (reencodado)')

# --- helper direto: lixo vira None, pequeno fica do mesmo tamanho ----------
check (user_mod ._avatar_thumbnail ('png',b'\x89PNG lixo qualquer')is None ,
'helper recusa bytes que nao decodificam')
pequeno =user_mod ._avatar_thumbnail ('png',make_image ('PNG',(100 ,80 )))
img =Image .open (io .BytesIO (pequeno ))if pequeno else None 
check (img is not None and img .size ==(100 ,80 ),
'helper mantem imagem pequena no tamanho original')

print ()
if errors :
    print ('%d FALHA(s):'%len (errors ))
    for label in errors :
        print (' -',label )
    sys .exit (1 )
print ('tudo ok')
