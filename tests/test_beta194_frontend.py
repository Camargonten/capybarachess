"""Beta 194 (frente frontend) — versoes alinhadas + auditoria XIV.

Sem mudanca visual nesta rodada (frentes de avaliacao e
backend): o teste trava a consistencia de versao entre config,
service worker (cache + precache) e template (?v= unico),
preserva a regra CSS do toast de conexao em modo foco byte a
byte (1x) e trava a auditoria de IDs estaticos do template
(489, nenhum duplicado).

Auditoria estrutural nova (300#300): interacao que falha em
silencio XIV, diferente das Betas 175-193: toda referencia
interna de SVG (<use href="#...", xlink:href="#..." ou
url(#...) em marker-end/fill) no markup inline ou nos JS
estaticos resolve para id do markup ou criado em string JS —
referencia sem destino some em silencio (icone/seta invisivel).
(O literal de getElementById ja e travado desde a Beta 191.)

python tests/test_beta199_frontend.py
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
    if not cond :
        errors .append (label )


def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as handle :
        return handle .read ()


check (re .search (r"APP_VERSION = '" + re.escape(APP_VERSION) + "'",
read ('core','config.py'))is not None ,
'APP_VERSION beta.204')
sw =read ('static','sw.js')
check (f'capybara-beta-shell-{SW_V}'in sw ,'SW cache v195')
tpl =read ('templates','index.html','index.html')
check (set (re .findall (r'\?v=(beta\d+)',sw ))=={ASSET_V},
'precache do SW todo em beta199')
check (set (re .findall (r'\?v=(beta\d+)',tpl ))=={ASSET_V},
'assets do template todos em beta199')

regra_toast =('body.beta-focus #connection-toast { bottom: '
'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check (tpl .count (regra_toast )==1 ,
'regra CSS do toast em modo foco preservada (1x)')

ids =re .findall (r'\bid="([^"]+)"',tpl )
check (len (ids )==597 ,f'597 ids (Ciclo 13: +1 painel adiado; Ciclo 6: +5 guerra/Google; Ciclo 5: tutorial fora) estaticos no template ({len (ids )})')
check (len (ids )==len (set (ids )),'nenhum id duplicado no template')

# --- auditoria XIV: referencia interna de SVG resolve -------------------
fontes =tpl +''.join (read ('static',nome )
for nome in sorted (os .listdir (
os .path .join (ROOT ,'static')))
if nome .endswith ('.js'))
criados =set (re .findall (r'id="([^"]+)"',fontes ))
criados |=set (re .findall (r"\.id\s*=\s*['\"]([^'\"]+)['\"]",fontes ))
criados |=set (re .findall (
r"setAttribute\(\s*['\"]id['\"]\s*,\s*['\"]([^'\"]+)['\"]",fontes ))
refs =set (re .findall (r'<use[^>]+(?:xlink:)?href="#([^"]+)"',fontes ))
refs |=set (re .findall (r'url\(#([A-Za-z0-9_-]+)\)',fontes ))
mortos =sorted (ref for ref in refs 
if ref not in ids and ref not in criados )
check (not mortos ,
f'toda referencia interna de SVG resolve (mortos: {mortos })')
check (len (refs )>=2 ,
f'referencias internas de SVG auditadas ({len (refs )})')

print ()
if errors :
    print (f'{len (errors )} FALHA(s):',errors )
    sys .exit (1 )
print ('Beta 194 (frontend) verde.')
