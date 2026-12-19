"""Beta 285 (500#416 fechado): assinatura dos assets SVG originais.

Os assets criados pelo projeto (avatares, banners, icone do app) passam
a carregar assinatura discreta em <metadata> + comentario no topo —
nada visivel muda na tela. Pecas/skins derivam do conjunto cburnett
(licenca original deles) e ficam SEM assinatura de autoria do Capybara;
o gate scripts/check_asset_signatures.py reprova os dois desvios e
roda no CI a cada push.

Rode contra um banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta294.db python3 tests/test_beta285_asset_signature.py
"""
import glob 
import importlib .util 
import os 
import sys 
import xml .etree .ElementTree as ET 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))

BASE_DIR =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
errors =[]


def read (*parts ):
    return open (os .path .join (BASE_DIR ,*parts ),encoding ='utf-8').read ()


def check (condition ,label ):
    print (('ok   'if condition else 'FALHA'),label )
    if not condition :
        errors .append (label )


        # Carrega o script de manutencao como modulo para testar a funcao assinar.
_spec =importlib .util .spec_from_file_location (
'check_asset_signatures',
os .path .join (BASE_DIR ,'scripts','check_asset_signatures.py'))
mod =importlib .util .module_from_spec (_spec )
_spec .loader .exec_module (mod )

originais =mod .assets_originais ()
terceiros =mod .assets_terceiros ()

# 1) Inventario: 25 avatars + 15 banners + 1 icone = 41 originais;
#    12 pecas + 13 skins x 12 = 168 de terceiros (cburnett).
check (len (originais )==61 ,f'61 assets originais ({len (originais )})')# Ciclo 9: +capa Sakura assinada; Ciclo 8: +capa Junina assinada; Ciclo 5: +3 capas novas
check (len (terceiros )==360 ,f'360 assets de terceiros ({len (terceiros )})')# Ciclo 9: +12 pecas skin Sakura; Ciclo 8: +12 pecas skin Junina (cburnett, sem assinatura)

# 2) Todo original assinado, XML valido e comentario no topo.
for caminho in originais :
    rel =os .path .relpath (caminho ,BASE_DIR )
    texto =open (caminho ,encoding ='utf-8').read ()
    check (mod .MARCADOR in texto ,f'{rel } assinado')
    check (texto .startswith ('<!-- Capybara Chess: asset original'),
    f'{rel } com comentario de origem')
    try :
        ET .parse (caminho )
        xml_ok =True 
    except ET .ParseError :
        xml_ok =False 
    check (xml_ok ,f'{rel } continua XML valido')

    # 3) Nenhum asset de terceiro carrega a assinatura.
sujos =[os .path .relpath (c ,BASE_DIR )for c in terceiros 
if mod .MARCADOR in open (c ,encoding ='utf-8').read ()]
check (not sujos ,f'pecas/skins sem assinatura ({len (sujos )} sujos)')

# 4) O gate do script passa limpo.
check (mod .conferir ()==[],'conferir() sem problemas')

# 5) assinar() e idempotente e nao quebra SVG sem assinatura.
amostra =('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
'<rect width="10" height="10"/></svg>')
assinado ,mudou =mod .assinar (amostra )
check (mudou and mod .MARCADOR in assinado ,'assinar aplica em SVG cru')
ET .fromstring (assinado )
de_novo ,mudou2 =mod .assinar (assinado )
check (not mudou2 and de_novo ==assinado ,'assinar e idempotente')
try :
    mod .assinar ('<rect/>')
    sem_svg_falhou =False 
except ValueError :
    sem_svg_falhou =True 
check (sem_svg_falhou ,'assinar recusa arquivo sem <svg>')

# 6) CI roda o gate no passo de sintaxe.
check ('check_asset_signatures.py'in read ('.github','workflows','deploy.yml'),
'deploy.yml roda check_asset_signatures')

# 7) NOTICE documenta a assinatura e a origem cburnett das pecas/skins.
notice =read ('NOTICE.md')
check ('check_asset_signatures.py'in notice and 'cburnett'in notice ,
'NOTICE.md documenta assinatura + cburnett')

# 8) Pinos de versao beta294.
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.296')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'SW shell-v296')
check (f'?v={ASSET_V}'in read ('templates','index.html','index.html'),
f'template ?v={ASSET_V}')
check (read ('BETA_CHANGELOG.md').startswith (f'# Capybara Chess Beta {APP_VERSION}'),
'changelog no topo beta.296')

print (f'\n{len (errors )} falha(s)')
sys .exit (1 if errors else 0 )
