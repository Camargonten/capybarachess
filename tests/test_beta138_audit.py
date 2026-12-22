"""Beta 138: auth/infra, jogo/social, frontend (auditoria paralela).

Fecha 500#75/100/102/115/150/187/191/205/216/217/229/349/358/383/
445/450/452/453/456/458/471/476/477/489/491/492/494 e
300#57/144/145/146/169/173/179/229/276/277.
DATABASE_PATH=/tmp/beta138.db python3 tests/test_beta138_audit.py
"""
import os ,sys 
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
# re-travado ciclo 3: import _versao antes do primeiro uso (NameError)
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
sw =read ('static','sw.js')
check (f'capybara-beta-shell-{SW_V}'in sw and f'?v={ASSET_V}'in sw and f'?v={ASSET_V}'in tpl ,'SW/assets beta138')
check (read ('BETA_CHANGELOG.md').startswith (f'# Capybara Chess Beta {APP_VERSION}'),'changelog beta138')
check ('body.beta-focus #connection-toast { bottom: calc(150px + env(safe-area-inset-bottom, 0px)); }'in tpl ,'regra CSS do Gabriel preservada')
game =read ('blueprints','game.py');const =read ('core','constants.py')
check ('OFFICIAL_BOTS'in const and 'Capivara Carinhosa'not in game ,'bots fonte unica (500#216/217)')
check ('intended_move'in game and 'intended_move: pendingConfirmUci'in tpl ,'claim FIDE UI+servidor (500#115)')
check ('opponent_avatar_hash'in game and 'avatar_hash='in tpl and 'opponentAvatarHash'in tpl ,'avatar por hash (500#191)')
check ('A avaliação desta partida ainda não foi calculada'in game and 'loadI18nLanguage'in tpl ,'espectador cache + frase 7 idiomas (500#150)')
for s in ('premovePieceAt','resetBoardInteraction','gameCreateInFlight','CapybaraAnimations'):
    check (s in tpl or s in read ('static','capybara-beta.js'),f'frontend {s }')
check ('calibrationAllowed'not in tpl ,'calibracao morta fora (300#229)')
check ('_masked_email'in read ('blueprints','auth.py'),'google_email mascarado (500#75)')
check ('MissionDefinition'in const ,'missoes nomeadas (300#179)')
# IDs sem duplicar (464 apos sair calibracao)
import re 
ids =re .findall (r' id="([^"]+)"',tpl )
check (len (ids )==len (set (ids )),f'IDs sem duplicar ({len (ids )})')
print ('ERROS:',errors )if errors else print ('TODOS OK')
sys .exit (1 if errors else 0 )
