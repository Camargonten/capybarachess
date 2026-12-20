"""Beta 189 (frente frontend) — versoes alinhadas + auditoria IX.

Sem mudanca visual nesta rodada (frentes de avaliacao e backend):
o teste trava a consistencia de versao entre config, service
worker (cache + precache) e template (?v= unico), preserva a
regra CSS do toast de conexao em modo foco byte a byte (1x) e
trava a auditoria de IDs estaticos do template (489, nenhum
duplicado).

Auditoria estrutural nova (300#300): interacao que falha em
silencio IX, diferente das Betas 175-188: caminho de asset
local (/static/...) referenciado no markup, nos JS estaticos
ou no service worker que nao existe em static/ — asset 404
silencioso (icone/peca/skin/folha inteira), analogo ao id
morto da Beta 183, a classe morta da Beta 186 e a referencia
ARIA sem destino da Beta 187. Referencias dinamicas (com
${...}) ficam fora: nao sao literais conferiveis.

python tests/test_beta189_frontend.py
"""
import glob 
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
check (f'capybara-beta-shell-{SW_V}'in sw ,'SW cache v189')
tpl =read ('templates','index.html','index.html')
check (set (re .findall (r'\?v=(beta\d+)',sw ))=={ASSET_V},
'precache do SW todo em beta189')
check (set (re .findall (r'\?v=(beta\d+)',tpl ))=={ASSET_V},
'assets do template todos em beta189')

regra_toast =('body.beta-focus #connection-toast { bottom: '
'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check (tpl .count (regra_toast )==1 ,
'regra CSS do toast em modo foco preservada (1x)')

ids =re .findall (r'\bid="([^"]+)"',tpl )
check (len (ids )==603 ,f'603 ids (Beta 345: +6 redesign; Ciclo 13: +1 painel adiado; Ciclo 6: +5 guerra/Google) estaticos no template ({len (ids )})')
check (len (ids )==len (set (ids )),'nenhum id duplicado no template')

# --- auditoria estrutural IX: asset local referenciado existe ----------
fontes =[tpl ]
for path in sorted (glob .glob (os .path .join (ROOT ,'static','*.js'))):
    with open (path ,encoding ='utf-8')as handle :
        fontes .append (handle .read ())

referenciados =set ()
for texto in fontes :
    for ref in re .findall (r'/static/[A-Za-z0-9_./${}-]+',texto ):
        if '${'in ref :
            continue # dinamico: nao e literal conferivel
        ref =ref .split ('?')[0 ].rstrip ('/')
        if '.'not in ref .rsplit ('/',1 )[-1 ]:
            continue # prefixo de diretorio montado em runtime
        referenciados .add (ref )

faltantes =sorted (
ref for ref in referenciados 
if not os .path .isfile (os .path .join (ROOT ,ref .lstrip ('/'))))
check (not faltantes ,
'nenhum asset /static/ referenciado faltando (%s)'%faltantes )
check (len (referenciados )>=20 ,
'auditoria encontrou assets literais (%d)'%len (referenciados ))

print ()
if errors :
    print (f'{len (errors )} FALHA(s):',errors )
    sys .exit (1 )
print ('Beta 189 (frontend) verde.')
