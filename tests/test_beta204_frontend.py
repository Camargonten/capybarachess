"""Beta 204 (frente frontend) — versoes alinhadas + auditoria CCC.

Sem mudanca visual nesta rodada (frentes de avaliacao e
backend): o teste trava a consistencia de versao entre config,
service worker (cache + precache) e template (?v= unico),
preserva a regra CSS do toast de conexao em modo foco byte a
byte (1x) e trava a auditoria de IDs estaticos do template
(489, nenhum duplicado).

Auditoria estrutural nova CCC (300#300), irma da BBB da
Beta 203 (aria-labelledby/aria-controls): toda referencia
literal de label for= no template e nos JS estaticos aponta
para id estatico do markup, com as contagens travadas
(12 referencias, 12 distintas, 0 mortas) — rotulo trocado por
engano deixa o campo sem clique nem leitura de tela, em
silencio para quem ve a tela.
"""
import os 
import re 
import sys 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
errors =[]


def check (cond ,label ):
    print (('ok   'if cond else 'FALHA'),label )
    if cond :
        return 
    errors .append (label )


def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as handle :
        return handle .read ()


check (re .search (r"APP_VERSION = '" + re.escape(APP_VERSION) + "'",
read ('core','config.py'))is not None ,
'APP_VERSION beta.204')
sw =read ('static','sw.js')
check (f'capybara-beta-shell-{SW_V}'in sw ,'SW cache v204')
tpl =read ('templates','index.html','index.html')
check (set (re .findall (r'\?v=(beta\d+)',sw ))=={ASSET_V},
'precache do SW todo em beta204')
check (set (re .findall (r'\?v=(beta\d+)',tpl ))=={ASSET_V},
'assets do template todos em beta204')

regra_toast =('body.beta-focus #connection-toast { bottom: '
'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check (tpl .count (regra_toast )==1 ,
'regra CSS do toast em modo foco preservada (1x)')

ids =re .findall (r'\bid="([^"]+)"',tpl )
check (len (ids )==597 ,f'597 ids (Ciclo 13: +1 painel adiado; Ciclo 6: +5 guerra/Google; Ciclo 5: tutorial fora) estaticos no template ({len (ids )})')
check (len (ids )==len (set (ids )),'nenhum id duplicado no template')

# --- auditoria CCC: label for= resolve para id do markup ---------------
fontes_js =tpl +''.join (read ('static',nome )
for nome in sorted (os .listdir (
os .path .join (ROOT ,'static')))
if nome .endswith ('.js'))
refs_for =re .findall (r'(?<![-\w])for\s*=\s*["\']([^"\']+)["\']',fontes_js )  # re-travado ciclo 3: data-*-for do admin nao e label
ids_estaticos =set (ids )
inexistentes =sorted (set (refs_for )-ids_estaticos )
check (not inexistentes ,
f'todo label for= resolve para id do markup '
f'(inexistentes: {inexistentes })')
check (len (refs_for )==21 ,# Beta 298: recontado (tempo personalizado)
f'referencias for= auditadas ({len (refs_for )})')
check (len (set (refs_for ))==21 ,
f'tokens for= distintos auditados ({len (set (refs_for ))})')

print ()
if errors :
    print (f'{len (errors )} FALHA(s):',errors )
    sys .exit (1 )
print ('Beta 204 (frontend) verde.')
